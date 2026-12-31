# Infra-Automation

Provision virtual machines with the same setup, plan and apply commands
across five virtualization platforms. Describe a VM in JSON and map its
image, network and storage to resources in your environment. Terraform
generates a plan for review before you make any changes.

**Development preview.** The installer, provider schemas and simulated plans
have been tested on WSL Ubuntu x86-64. Live provisioning and guest boot
still need verification on each platform. Start in a disposable lab.

| Platform | Wizard choice | What to prepare |
| --- | --- | --- |
| Proxmox VE | `proxmox` | Single-disk template, bridge and datastore |
| VMware vCenter | `vsphere` | VM template, cluster, port group and datastore |
| Standalone VMware ESXi | `esxi` | Writable API access and a bootable ISO on the datastore |
| KVM via libvirt | `libvirt` | Existing qcow2 volume, storage pool and network |
| XCP-ng via Xen Orchestra | `xcpng` | Template, network and storage repository labels |

## Get started

Use Bash on Linux, WSL Ubuntu or macOS. You need Git, curl, tar, awk,
sha256sum or shasum, and internet access. Use a private, writable checkout.

```bash
git clone https://github.com/bdunigan80/Infra-Automation.git
cd Infra-Automation
bash setup.sh
```

Setup installs pinned tools under `bin/`, creates an Ansible virtual
environment and walks you through your platform settings. It downloads
the selected provider and tests it using simulated data. No hypervisor
login is needed during setup.

Review the two JSON files under `environments/local/<environment>/`.
With the default environment and VM names, run

```bash
bash infra.sh doctor lab web-01
```

When you are ready to contact your hypervisor, generate a plan.

```bash
bash infra.sh plan lab web-01
```

Review every action before running `bash infra.sh apply lab web-01`.
Apply requires explicit confirmation. The workflow blocks deletion and
replacement. Keep credentials out of configuration files. Back up the
local configuration and `~/.local/state/infra-automation/` together.

## Guides

- [Initial setup and wizard prompts (PDF)](docs/Initial-Setup.pdf)
- [Deployment commands (PDF)](docs/Deployment-Commands.pdf)
- [VM prerequisites, state recovery and test commands](docs/PORTABLE-VM.md)
- [Configuration, provider mappings and offline examples](docs/PORTABLE-ARCHITECTURE.md)

Kubernetes examples cover offline validation and name resolution only.

## Try the examples without installing providers

With Python 3.10 or newer, run these checks from the project root.

```bash
python3 -B -m infra_config resolve examples/portable/proxmox.json examples/portable/vm.json
python3 -B -m unittest discover -s tests/portable
```
