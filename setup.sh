#!/usr/bin/env bash
# Bootstrap without a system Python, Terraform or Ansible.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
for tool in curl tar awk; do
  command -v "$tool" >/dev/null || { echo "Missing bootstrap prerequisite: $tool" >&2; exit 1; }
done
case "$(uname -s):$(uname -m)" in
  Linux:x86_64) platform=linux_amd64; target=x86_64-unknown-linux-gnu ;;
  Linux:aarch64) platform=linux_arm64; target=aarch64-unknown-linux-gnu ;;
  Darwin:x86_64) platform=darwin_amd64; target=x86_64-apple-darwin ;;
  Darwin:arm64) platform=darwin_arm64; target=aarch64-apple-darwin ;;
  *) echo "Use Linux, WSL Ubuntu or macOS on x86_64 or arm64." >&2; exit 1 ;;
esac
read -r uv_version tf_version python_version < portable/versions
read -r uv_hash tf_hash < <(awk -v os="$platform" '$1 == os {print $2, $3}' portable/checksums)
bin="$PWD/bin/$platform"
mkdir -p "$bin"
scratch=$(mktemp -d "$bin/.setup.XXXXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
fetch() {
  curl --proto '=https' --proto-redir '=https' -fsSL --retry 1 --max-time 180 "$1" -o "$scratch/archive"
  if command -v sha256sum >/dev/null; then
    actual=$(sha256sum < "$scratch/archive")
  else
    actual=$(shasum -a 256 < "$scratch/archive")
  fi
  if [[ $actual != "$2 "* ]]; then echo "Archive checksum mismatch" >&2; exit 1; fi
}
uv="$bin/uv-$uv_version"
tf="$bin/terraform-$tf_version"
if [[ ! -x $uv ]]; then
  fetch "https://github.com/astral-sh/uv/releases/download/$uv_version/uv-$target.tar.gz" "$uv_hash"
  tar -xzf "$scratch/archive" -C "$scratch" "uv-$target/uv"
  mv "$scratch/uv-$target/uv" "$uv"
fi
export UV_PYTHON_INSTALL_DIR="$bin/python" UV_CACHE_DIR="$bin/cache" UV_NO_CONFIG=1 UV_LINK_MODE=copy
export UV_HTTP_TIMEOUT=90 UV_HTTP_RETRIES=1
"$uv" python install --no-bin "$python_version"
if [[ ! -x $tf ]]; then
  fetch "https://releases.hashicorp.com/terraform/$tf_version/terraform_${tf_version}_$platform.zip" "$tf_hash"
  interpreter=$("$uv" python find --managed-python "$python_version")
  "$interpreter" -I -m zipfile -e "$scratch/archive" "$scratch"
  chmod 700 "$scratch/terraform"
  mv "$scratch/terraform" "$tf"
fi
"$uv" venv --allow-existing --managed-python --python "$python_version" "$bin/venv-$python_version"
python="$bin/venv-$python_version/bin/python"
"$uv" pip sync --python "$python" --require-hashes portable/requirements.lock
ln -sfn "terraform-$tf_version" "$bin/terraform"
ln -sfn "venv-$python_version" "$bin/venv"
ln -sfn "$platform" "$PWD/bin/current"
if [[ ${1:-} == --tools-only ]]; then
  echo "Toolchain ready. Run bash infra.sh doctor ENVIRONMENT VM to initialize its provider."
  exit 0
fi
"$python" -B -m infra_config.workflow setup "$@"
