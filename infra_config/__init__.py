"""Offline provider contracts and logical-to-native resolution."""
from dataclasses import dataclass
from typing import Protocol

from .schema import APP, VM, COUNT, NATIVE, ConfigError, environment, record, validate


class VirtualizationAdapter(Protocol):
    image: dict
    automatic: bool

    def resolve(self, spec: dict, settings: dict) -> dict: ...


def lookup(settings, category, name):
    try:
        return settings[category][name]
    except KeyError:
        raise ConfigError(f"No {category} mapping for {name}") from None


@dataclass(frozen=True)
class MappingAdapter:
    image: dict
    network_key: str
    storage_key: str
    automatic: bool = False

    def resolve(self, spec, settings):
        placement = spec.get("placement")
        if placement and placement["mode"] == "automatic" and not self.automatic:
            raise ConfigError("Automatic placement unavailable for this provider")
        return {
            **lookup(settings, "images", spec["image"]),
            self.network_key: lookup(settings, "networks", spec["network"]["name"]),
            self.storage_key: lookup(settings, "storage", spec["storage"]["class"])
        }


PROVIDERS: dict[str, VirtualizationAdapter] = {
    "proxmox": MappingAdapter(record({"template_id": COUNT, "template_node": NATIVE}),
                              "network_bridge", "datastore_id", automatic=True),
    "vsphere": MappingAdapter(record({"template": NATIVE}), "port_group", "datastore"),
    "esxi": MappingAdapter({"oneOf": [record({"iso": NATIVE}), record({"ova": NATIVE})]},
                           "port_group", "datastore"),
    "libvirt": MappingAdapter(record({"base_volume": NATIVE}), "network", "pool"),
    "xcpng": MappingAdapter(record({"template": NATIVE}), "network", "storage_repository"),
}
SCHEMAS = {"Environment": environment(PROVIDERS), "VirtualMachine": VM,
           "KubernetesApplication": APP}


def resolve_application(spec, settings):
    native = {"context": settings["context"], "storageClasses": {}}
    for volume, request in spec.get("storage", {}).items():
        native["storageClasses"][volume] = lookup(settings, "storageClasses", request["class"])
    if spec.get("exposure", {}).get("enabled"):
        if "exposure" not in settings:
            raise ConfigError("Application requires an exposure integration")
        native["exposure"] = settings["exposure"]
    return native


def resolve(env, project):
    validate(env, SCHEMAS["Environment"])
    if not isinstance(project, dict) or project.get("kind") not in (
            "VirtualMachine", "KubernetesApplication"):
        raise ConfigError("Expected a VirtualMachine or KubernetesApplication")
    kind = project["kind"]
    validate(project, SCHEMAS[kind])
    if project["metadata"]["environment"] != env["metadata"]["name"]:
        raise ConfigError("Project belongs to a different environment")
    vm = kind == "VirtualMachine"
    integration, mode = ("virtualization", "managed") if vm else ("kubernetes", "use-existing")
    settings = env["spec"].get(integration, {})
    if settings.get("mode") != mode:
        raise ConfigError(f"{integration} requires mode {mode} for this project")
    if vm:
        provider = settings["provider"]
        native = PROVIDERS[provider].resolve(project["spec"], settings)
        native["connectionRef"] = settings["connectionRef"]
    else:
        provider = "kubernetes"
        native = resolve_application(project["spec"], settings)
    return {"offline": True, "provider": provider, "project": project, "native": native}
