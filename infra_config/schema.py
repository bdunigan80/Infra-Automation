"""Small typed configuration vocabulary with JSON Schema export."""
import re


class ConfigError(ValueError):
    pass


def record(required, **optional):
    return dict(type="object", properties={**required, **optional},
                required=list(required), additionalProperties=False)


def mapping(value):
    return dict(type="object", propertyNames=NAME, additionalProperties=value)


def choice(*values):
    return dict(type="string", enum=list(values))


NAME = dict(type="string", pattern="^[a-z0-9]([a-z0-9-]*[a-z0-9])?$", maxLength=63)
REF = dict(type="string", pattern="^[A-Z_][A-Z0-9_]*$")
NATIVE = dict(type="string", pattern="^[A-Za-z0-9_./-][A-Za-z0-9_./ -]*$")
COUNT = dict(type="integer", minimum=1)
BOOL = dict(type="boolean")
VERSION = "infra-automation/v1"


def document(kind, spec, project=True):
    metadata = {"name": NAME}
    if project:
        metadata["environment"] = NAME
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        **record({"apiVersion": choice(VERSION), "kind": choice(kind),
                  "metadata": record(metadata), "spec": spec})
    }


HOST = dict(type="string", pattern="^[a-zA-Z0-9][a-zA-Z0-9.-]*(:[0-9]{1,5})?$")
USER = dict(type="string", pattern="^[a-zA-Z0-9_.@-]+$")
TARGETS = {
    "proxmox": record({"endpoint": HOST, "node": NATIVE}),
    "vsphere": record({"endpoint": HOST, "user": USER, "datacenter": NATIVE, "cluster": NATIVE}),
    "esxi": record({"endpoint": HOST, "user": USER, "host": NATIVE, "guest_id": NATIVE}),
    "xcpng": record({"endpoint": HOST}),
    "libvirt": record({"endpoint": dict(type="string", pattern="^qemu(\\+ssh://([a-zA-Z0-9_.-]+@)?[a-zA-Z0-9.-]+/|:///)(system|session)$")})
}


def environment(providers):
    options = []
    for name, adapter in providers.items():
        options.append(record({
            "provider": choice(name), "mode": choice("managed", "discover"),
            "connectionRef": REF, "images": mapping(adapter.image),
            "networks": mapping(NATIVE), "storage": mapping(NATIVE)
        }, target=TARGETS[name]))
    disabled = record({"mode": choice("disabled")})
    cluster = record({
        "mode": choice("use-existing", "discover"), "context": NATIVE
    }, storageClasses=mapping(NAME), exposure=choice(
        "ingress", "gateway", "loadbalancer", "external", "caddy"))
    spec = record({}, virtualization={"oneOf": [disabled, *options]},
                  kubernetes={"oneOf": [disabled, cluster]})
    spec["minProperties"] = 1
    return document("Environment", spec, project=False)


VM = document("VirtualMachine", record({
    "image": NAME, "compute": record({"cores": COUNT, "memory_mb": COUNT}),
    "storage": record({"class": NAME, "size_gb": COUNT}),
    "network": record({"name": NAME, "addressing": choice("dhcp")})
}, placement={"oneOf": [
    record({"mode": choice("automatic")}),
    record({"mode": choice("fixed"), "node": NATIVE})
]}, configuration=record({"ansible": BOOL})))

APP = document("KubernetesApplication", record({
    "namespace": NAME, "service": record({"port": {**COUNT, "maximum": 65535}})
}, deployment=record({"replicas": COUNT}),
    storage=mapping(record({"class": NAME, "size": dict(
        type="string", pattern="^[1-9][0-9]*(Mi|Gi|Ti)$")}, read_only=BOOL)),
    exposure={"oneOf": [
        record({"enabled": {"const": False, "type": "boolean"}}),
        record({"enabled": {"const": True, "type": "boolean"},
                "hostname": NAME, "tls": BOOL})
    ]}, authentication=record({"required": BOOL})))


def validate(value, schema, path="$"):
    """Validate only the fixed vocabulary above. Never accept external schemas."""
    if "oneOf" in schema:
        errors = []
        options = schema["oneOf"]
        # Each union has disjoint literal tags. Narrow errors to the chosen variant.
        if isinstance(value, dict):
            for tag in ("provider", "mode", "enabled"):
                if tag in value:
                    matches = [o for o in options if value[tag] in
                               o["properties"].get(tag, {}).get("enum", [])]
                    if matches:
                        options = matches
                        break
        for option in options:
            try:
                validate(value, option, path)
            except ConfigError as error:
                errors.append(str(error))
        if len(errors) != len(options) - 1:
            raise ConfigError(f"{path} must match one option. " + " | ".join(dict.fromkeys(errors)))
        return
    kind = schema["type"]
    if type(value) is not {"object": dict, "string": str, "integer": int, "boolean": bool}[kind]:
        raise ConfigError(f"{path} must be {kind}")
    if value not in schema.get("enum", [value]) or value != schema.get("const", value):
        raise ConfigError(f"{path} expected {schema.get('enum', schema.get('const'))}")
    if kind == "object":
        if len(value) < schema.get("minProperties", 0):
            raise ConfigError(f"{path} needs an integration")
        for key in schema.get("required", []):
            if key not in value:
                raise ConfigError(f"{path}.{key} is required")
        for key, item in value.items():
            if "propertyNames" in schema:
                validate(key, schema["propertyNames"], path + " key")
            rule = schema.get("properties", {}).get(key, schema["additionalProperties"])
            if rule is False:
                raise ConfigError(f"{path} contains an unknown field {ascii(key)}")
            validate(item, rule, f"{path}.{key}")
    elif kind == "string":
        if (not re.fullmatch(schema.get("pattern", ".*"), value)
                or len(value) > schema.get("maxLength", len(value))
                or len(value) < schema.get("minLength", 0)):
            raise ConfigError(f"{path} has invalid format")
    elif kind == "integer" and not schema["minimum"] <= value <= schema.get("maximum", value):
        raise ConfigError(f"{path} outside supported range")
