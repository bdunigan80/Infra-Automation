#!/usr/bin/env bash
# Networked installer test. Uses only public package registries.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
scratch=$(mktemp -d "${TMPDIR:-$HOME}/ia-install.XXXXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
export HOME="$scratch/home"
repo="$scratch/test checkout"
mkdir -p "$HOME" "$repo/portable/providers/libvirt"
cp setup.sh infra.sh "$repo/"
cp -R infra_config "$repo/"
cp portable/{versions,checksums,requirements.lock} "$repo/portable/"
cp portable/providers/libvirt/{*.tf,*.tftest.hcl,.terraform.lock.hcl} "$repo/portable/providers/libvirt/"
cd "$repo"
printf 'libvirt\nfixture\nsample\n\nlinux.qcow2\n\n\n' | bash setup.sh
test -s environments/local/fixture/sample.vm.json
test -s "$HOME/.local/state/infra-automation/fixture/target.json"
bash setup.sh --tools-only
bash infra.sh doctor fixture sample
bin/current/venv/bin/ansible-playbook --version
# Deliberately incorrect checksums must stop installation before extraction.
mv bin tested
awk '{print $1, "bad", "bad"}' portable/checksums > portable/bad
mv portable/bad portable/checksums
if bash setup.sh --tools-only 2>error.log; then
  echo "Accepted a bad digest" >&2
  exit 1
fi
grep -F 'Archive checksum mismatch' error.log
echo "Bootstrap tests passed"
