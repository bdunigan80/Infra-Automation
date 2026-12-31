#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
export CHECKPOINT_DISABLE=1 TF_IN_AUTOMATION=1
tf="$PWD/bin/current/terraform"
"$tf" fmt -recursive -check portable
status=0
for profile in proxmox libvirt esxi vsphere xcpng; do
  echo "Testing $profile"
  dir=portable/providers/$profile
  if [[ ! -d $dir/.terraform/providers ]]; then
    "$tf" -chdir="$dir" init -backend=false -lockfile=readonly -input=false
  fi
  "$tf" -chdir="$dir" validate -no-color || status=1
  "$tf" -chdir="$dir" test -no-color || status=1
done
exit "$status"
