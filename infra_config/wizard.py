"""Collect nonsecret, provider-specific settings for one portable environment."""
from . import PROVIDERS, ConfigError, resolve, validate
from .schema import NAME, NATIVE, TARGETS, VERSION, COUNT, choice


def ask(label, rule=NATIVE, default=None):
    while True:
        answer = input(label + (f" [{default}]" if default is not None else "") + ": ").strip()
        answer = answer or default
        try:
            if rule == COUNT and answer:
                answer = int(answer)
            validate(answer, rule, label)
            return answer
        except ValueError as error:
            print(error)


def wizard():
    print("VM setup. Use trusted endpoints and existing DHCP-ready images. No passwords here.")
    provider = ask("Provider (proxmox/vsphere/esxi/libvirt/xcpng)", choice(*PROVIDERS))
    env = ask("Environment name", NAME, "lab")
    name = ask("First VM name", NAME, "web-01")
    fields = TARGETS[provider]["properties"]
    if provider == "libvirt":
        endpoint = ask("Libvirt URI (local or qemu+ssh)", fields["endpoint"], "qemu:///system")
    else:
        endpoint = ask({"xcpng": "Xen Orchestra", "vsphere": "vCenter",
                        "proxmox": "Proxmox", "esxi": "Standalone ESXi"}[provider]
                       + " hostname or IP (optional :port)", fields["endpoint"])
    target = {"endpoint": endpoint}
    if provider == "proxmox":
        image = {"template_id": ask("Template ID (one scsi0 disk)", COUNT),
                 "template_node": ask("Template node")}
        target["node"] = ask("Target node or automatic", default=image["template_node"])
        network = ask("Bridge", default="vmbr0")
        storage = ask("Datastore ID")
    elif provider in ("vsphere", "esxi"):
        target["user"] = ask("VMware username (UPN or local)", fields["user"])
        if provider == "vsphere":
            target["datacenter"] = ask("Datacenter")
            target["cluster"] = ask("Compute cluster")
            image = {"template": ask("VM template inventory path")}
        else:
            print("Direct ESXi uses a bootable ISO on the target datastore. Use unattended media for automatic OS setup.")
            target["host"] = ask("Inventory host name", default=endpoint.split(":")[0])
            target["guest_id"] = ask("Guest OS identifier", default="ubuntu64Guest")
            image = {"iso": ask("Datastore-relative ISO path", dict(
                type="string", pattern=r"^[A-Za-z0-9_-][A-Za-z0-9_./ -]*\.iso$"))}
        network = ask("Port group", default="VM Network")
        storage = ask("Datastore")
    elif provider == "libvirt":
        image = {"base_volume": ask("Existing qcow2 base volume name")}
        network = ask("Libvirt network", default="default")
        storage = ask("Pool containing the base volume", default="default")
    else:
        image = {"template": ask("Xen Orchestra template label")}
        network = ask("Network label")
        storage = ask("Storage repository label")
    settings = {
        "provider": provider, "mode": "managed", "target": target,
        "connectionRef": "IA_" + env.upper().replace("-", "_") + "_CREDENTIAL",
        "images": {"base": image}, "networks": {"lan": network}, "storage": {"standard": storage}
    }
    environment = {"apiVersion": VERSION, "kind": "Environment", "metadata": {"name": env},
                   "spec": {"virtualization": settings}}
    project = {"apiVersion": VERSION, "kind": "VirtualMachine",
               "metadata": {"name": name, "environment": env},
               "spec": {"image": "base", "compute": {"cores": 2, "memory_mb": 2048},
                        "storage": {"class": "standard", "size_gb": 32},
                        "network": {"name": "lan", "addressing": "dhcp"}}}
    return environment, project


def inputs(environment, project):
    resolved = resolve(environment, project)
    provider = resolved["provider"]
    if provider not in PROVIDERS:
        raise ConfigError("This workflow requires a VirtualMachine")
    settings = environment["spec"]["virtualization"]
    if "target" not in settings:
        raise ConfigError("Missing deployment target. Run bash setup.sh")
    target = settings["target"].copy()
    endpoint = target["endpoint"]
    if provider != "libvirt" and ":" in endpoint and not 1 <= int(endpoint.split(":")[1]) <= 65535:
        raise ConfigError("Invalid endpoint port")
    if provider == "proxmox":
        target["endpoint"] = "https://" + endpoint + ("" if ":" in endpoint else ":8006")
    if provider == "xcpng":
        target["endpoint"] = "wss://" + endpoint
    spec = project["spec"]
    native = resolved["native"].copy()
    native.pop("connectionRef")
    if provider == "esxi":
        path = native.get("iso", "")
        if not path.endswith(".iso") or path.startswith("/") or ".." in path.split("/"):
            raise ConfigError("Standalone ESXi requires a datastore-relative ISO. OVA needs vCenter.")
    if "placement" in spec:
        if provider != "proxmox":
            raise ConfigError("Only Proxmox supports per-VM node overrides")
        target["node"] = spec["placement"].get("node", "automatic")
    vm = {**target, **native, **spec["compute"], "name": project["metadata"]["name"],
          "size_gb": spec["storage"]["size_gb"]}
    return provider, vm
