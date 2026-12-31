# Portable VM setup and deployment

**First installation** — follow the [step-by-step wizard walkthrough](Initial-Setup.pdf)
or open the [HTML guide](Initial-Setup.html) in a browser.

**Already configured** — use the [deployment command reference](Deployment-Commands.pdf)
or [HTML edition](Deployment-Commands.html) for the day-to-day sequence.

The VM workflow targets one hypervisor environment at a time. It runs on
the operator's workstation and stores Terraform state locally.

**Validation level** — tested with real tool downloads, provider schemas and
mock plans on WSL Ubuntu x86-64. Live VM creation and guest boot still need
acceptance testing for each platform.

## 1. Prepare the workstation

Use Bash in WSL Ubuntu or a Linux or macOS shell. On Windows launch WSL
first. The bootstrap requires curl, tar, awk, sha256sum or shasum, standard
shell utilities, internet access, and a private writable checkout that supports
symlinks and executable files. Prefer the Linux filesystem in WSL for faster
installs. Supported download targets are glibc Linux and macOS on x86-64
and arm64. Use one checkout per platform.

```bash
cd /path/to/Infra-Automation
bash setup.sh
```

No system Python, Terraform, pip, Ansible, unzip or administrator rights are
required. The script downloads uv and Terraform, checks their pinned SHA-256
digests, installs managed CPython and builds a virtual environment. It syncs
Ansible Core and its dependencies from a hash-locked file. Executables are
under `bin/current/terraform` and `bin/current/venv/bin/`. The wizard initializes
the selected Terraform provider, runs validation and a synthetic plan.
It contacts public package services. It does not need a hypervisor login.

Review `portable/versions` (uv, Terraform, Python), `portable/checksums`,
`portable/requirements.in`, `portable/requirements.lock`, and the provider
version and lock files together before changing pins. Update hashes from
trusted upstream releases. Rebuild the Python lock with uv pip compile
and --generate-hashes. Match required_version in all Terraform roots.
Use `bash setup.sh --tools-only` to restore tools without making another
environment. Use doctor afterwards to reinstall the provider.

## 2. Select a platform

Supply an environment name and VM name, using lower-case alphanumeric
characters and internal hyphens. Use a new environment for each independent
target. Supply the hostname or IPv4 address with optional port, without a
URL scheme. Libvirt uses a URI. Use trusted server certificates. Make sure
the selected credentials can read inventory and create the requested VM.

| Wizard selection | Questions and prerequisites |
| --- | --- |
| proxmox | HTTPS endpoint (default port 8006), template ID and source node, target node or automatic, bridge and datastore. Use a DHCP-ready single scsi0 template. Allow full clones and node inventory reads. Provide a complete user@realm!token=secret API token. |
| vsphere | vCenter endpoint, username, datacenter, compute cluster, template, port group and datastore. Use a DHCP-ready single-disk SCSI template and a cluster that can place the VM. Supply the account password. |
| esxi | Standalone ESXi endpoint with writable API access, username, inventory host, guest OS ID, datastore-relative ISO path, port group and datastore. Supply the account password. The ISO must already be on that datastore, for example images/linux.iso. |
| libvirt | Local qemu:///system or qemu:///session, or qemu+ssh://user@host/system. Grant libvirt access and set up trusted SSH keys for remote use. Provide an existing qcow2 base volume, network and pool. Derived disks depend on the backing file in that pool. |
| xcpng | Xen Orchestra endpoint over WSS, unique template, network and storage repository labels and an XO token. Direct XAPI access is outside this profile. Use a single-disk template. |

Standalone ESXi creates a VM with a blank disk and attached boot media.
Use unattended media to automate OS installation, or finish installation
in the console. The [VMware provider documentation](https://raw.githubusercontent.com/vmware/terraform-provider-vsphere/v2.18.0/docs/resources/virtual_machine.md)
requires vCenter for cloning and OVF/OVA deployment.

For Proxmox, automatic selection filters visible online nodes by reported
memory and CPU count, preferring lower CPU load then more available memory.
Initial placement is retained in state. Use it only if every candidate has
the correct bridge, storage, clone access and health. It does not check quorum
or reserve capacity. Otherwise use a fixed node. The provider allocates VM
IDs.

## 3. Review and deploy

Run these commands from the project root in Bash. Substitute your environment
and VM names everywhere, including in the confirmation prompt. Skip setup
when working with an existing VM. Check that you are using the original
workstation and OS account so Terraform can find its local state.

With the default names, setup creates two ignored files.

- `environments/local/lab/environment.json` holds target details and mappings.
- `environments/local/lab/web-01.vm.json` requests two cores, 2048 MiB memory,
  a 32 GiB disk, one network and DHCP. Review disk size against the source
  image before planning. Configure DHCP, unique guest identity, SSH access and
  filesystem growth inside your image or unattended installer.

To add another VM copy the VM file under a new name such as
`web-02.vm.json` and change metadata.name to web-02. Keep metadata.environment
equal to the directory name. Check that the name and disk are unused in
the target inventory. The workflow does not import existing resources.

```bash
bash infra.sh doctor lab web-01
```

Wait for `Offline validation passed`, then generate the plan.

```bash
bash infra.sh plan lab web-01
```

Doctor checks local configuration and provider installation. Plan is the first
command that contacts the selected hypervisor. It can fail on inventory,
authorization or connectivity. Some API checks happen only at apply time.
The terminal prompts privately for a credential unless the variable named
by connectionRef is set. For example, lab uses IA_LAB_CREDENTIAL.
Use a private terminal or secret manager. The wrapper passes the value
through an ephemeral Terraform variable. Libvirt uses local or SSH access.
Keep secrets out of files, commands and logs.

Verify the provider, endpoint, environment, VM name and state directory
printed by the wrapper. Check the proposed CPU, RAM, disk and network.
Stop if an existing VM unexpectedly appears as a new resource. Check the
state directory and actual inventory before taking any further action.

After reviewing the plan, run

```bash
bash infra.sh apply lab web-01
```

Apply displays the saved plan again and requires typing `lab/web-01`.
The wrapper blocks deletion and replacement, checks plan and configuration
digests, and consumes the review record before execution. A failed or
interrupted apply requires checking actual inventory and state before
replanning. Confirm boot and the assigned IP in the hypervisor or DHCP server.
Terraform completion alone does not demonstrate guest readiness.

For a Linux guest with Python installed, verify its SSH host key first.
Then test access using the project Ansible environment, substituting
the correct user and guest address. The trailing comma indicates inline inventory.

```bash
bin/current/venv/bin/ansible-playbook -i '192.0.2.10,' -u ubuntu portable/verify-guest.yml
```

Ansible is a separate operator action. The optional configuration.ansible
flag prints a reminder. Run your preferred playbook separately.

## 4. Update a VM

Edit the existing VM JSON in place. Run doctor and plan with the same two
names. A new plan invalidates the old approval record even if planning
fails after the old record is cleared. Review the proposed changes and
apply using the same procedure. If Terraform requires replacing the guest,
stop and plan a separate migration. The wrapper blocks replacement.

## 5. State and recovery

Back up the environment files and the private directory
`~/.local/state/infra-automation/<environment>/` together. It contains
target.json and a subdirectory per VM with local Terraform state, plans and
review data. Do not publish it. Other users or workstations have separate
state and must not manage the same VM. Keep the same checkout and operating
system account throughout a deployment. The lock covers local operations only.

If a target changes, use a separately reviewed migration. Avoid renaming
existing VM files to move a guest. If a state file disappears after an apply
attempt, stop and reconcile the guest with backups before resuming. Re-running
setup cannot recover state. This workflow has no destroy or import command.

## Reproduce the checks

Run from the project root. The install test downloads tools into a temporary
checkout, uses a synthetic libvirt environment, checks reruns and rejects
a deliberately invalid checksum. Provider and smoke tests may contact
registries but use mock providers for VM planning.

```bash
bash setup.sh --tools-only
bin/current/venv/bin/python -B -m unittest discover -s tests/portable
bash tests/portable/providers.sh
PYTHONPATH=. bin/current/venv/bin/python -B tests/portable/smoke.py
bash tests/portable/bootstrap.sh
```
