# Portable infrastructure configuration

The [VM workflow](PORTABLE-VM.md) adds a deployment target to this offline
contract. The example environments remain mapping-only fixtures.

A project describes what to run. An environment translates names such as
`management` and `standard` into local resources. Keep real environment files in
the ignored `environments/local/` directory. Use a distinct environment name for
each lab. The examples deliberately share one name to demonstrate portability.

## Try a different hypervisor

Run from the repository root with Python 3.10 or newer. The CLI uses only
the standard library.

```bash
samples=examples/portable
python3 -B -m infra_config validate "$samples/proxmox.json"
python3 -B -m infra_config resolve "$samples/proxmox.json" "$samples/vm.json"
python3 -B -m infra_config resolve "$samples/libvirt.json" "$samples/vm.json"
python3 -B -m infra_config resolve "$samples/kubernetes.json" "$samples/app.json"
```

The first VM uses template 9010 on node-a, bridge vmbr1 and local-lvm.
The second uses a qcow2 base volume and the default libvirt network and pool.
Both request two cores, 2048 MiB RAM and a 32 GiB disk. No connection is opened.
The output preserves the request under `project` and adds resolved fields under
`native`. Treat output as local inventory information.

## Configuration contract

Each JSON document declares `apiVersion` equal to `infra-automation/v1`,
a `kind`, `metadata` and a `spec`. Use the examples as starting points.
Export the draft 2020-12 schemas for editor or installer use with

```bash
python3 -B -m infra_config schema Environment
python3 -B -m infra_config schema VirtualMachine
python3 -B -m infra_config schema KubernetesApplication
```

The CLI additionally checks duplicate keys, environment identity, modes,
capabilities and referenced mappings. Use integer literals for whole numbers.
A successful validation says nothing about connectivity or permissions.

An Environment can contain either or both of the following sections.

| Section | Mode for project resolution | Inputs |
| --- | --- | --- |
| virtualization | managed | provider, connectionRef, images, networks, storage |
| kubernetes | use-existing | context, optional storageClasses and exposure |

Omit an unused section or specify `{"mode":"disabled"}`. Mode `discover`
reserves a configured integration for future read-only discovery and blocks
project resolution. Empty VM mapping objects are valid during setup.
The checker never reads the variable named by `connectionRef` or loads a
kubeconfig. Use symbolic references only. Keep credentials out of all documents.

## Provider boundary

The virtualization adapter declares its image schema, placement capability
and a pure resolve operation. Register adapters in `infra_config.PROVIDERS`.
Add a synthetic environment and test the shared VM fixture against it.

| Profile | Image input | Network and storage |
| --- | --- | --- |
| proxmox | template ID and source node | bridge and datastore |
| vsphere (vCenter) | template inventory path | port group and datastore |
| esxi (standalone) | datastore ISO for deployment, older OVA mapping for offline use only | port group and datastore |
| libvirt (KVM) | base volume | network and pool |
| xcpng | template | network and storage repository |

The resolver maps names offline. The VM workflow passes the resolved inputs
to the selected Terraform root under `portable/providers/`. Guests must use
DHCP. Omit placement to use the environment target. Only Proxmox supports
per-VM node overrides and automatic node selection at plan time.

## Existing Kubernetes clusters

Cluster provisioning is independent of application management. A context
identifies the target. The common Kubernetes API supports a shared workload
workflow. Cluster-specific prerequisites include access rights, storage
provisioners, ingress or Gateway controllers and load balancer implementations.
A project without storage or external exposure needs no mappings for either.

The app example maps a volume to standard-rwo and requests Ingress.
An exposure choice records intent only. A hostname is a label pending a DNS
zone choice. DNS, certificates, authentication, read-only mounts and Ansible
settings are not enacted. The app contract describes deployment settings
and still needs a workload source such as a chart or manifest before deployment.

## Execution boundary

The VM wizard records the selected provider, endpoint, target settings and
credential reference in a local binding. Terraform plans read actual inventory
where supported. Discovery, license verification and server identity checks
beyond the provider transport are outside the offline validator. Existing
resources require separate reconciliation. Kubernetes remains offline only.

Run the synthetic suite with `python3 -B -m unittest discover -s tests/portable`.
