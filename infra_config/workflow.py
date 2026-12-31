"""Portable VM workflow. Never source inherited environment files."""
import argparse
import fcntl
import getpass
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from . import ConfigError, validate
from .__main__ import read
from .schema import NAME
from .wizard import inputs, wizard

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "bin/current"
LOCAL = ROOT / "environments/local"
STATE = Path.home() / ".local/state/infra-automation"
FILES = ("provider.tf", "main.tf", ".terraform.lock.hcl")


def module(provider):
    return ROOT / "portable/providers" / provider


def write(path, value):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")
    os.replace(stream.name, path)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def process_env():
    # Do not inherit TF_CLI_ARGS, workspaces, provider credentials or insecure flags.
    keep = ("HOME", "PATH", "LANG", "LC_ALL", "SSH_AUTH_SOCK", "SSL_CERT_FILE",
            "SSL_CERT_DIR", "HTTPS_PROXY", "NO_PROXY", "TMPDIR")
    return {**{k: os.environ[k] for k in keep if k in os.environ},
            "TF_IN_AUTOMATION": "1", "TF_INPUT": "0", "CHECKPOINT_DISABLE": "1",
            "TF_CLI_CONFIG_FILE": "/dev/null"}


def terraform(directory, *args, credential=None, capture=False):
    env = process_env()
    if credential:
        env["TF_VAR_credential"] = credential
    result = subprocess.run([BIN / "terraform", *args], cwd=directory, env=env, check=True,
                            text=True, stdout=subprocess.PIPE if capture else None,
                            timeout=3600 if args[0] == "apply" else 600)
    return result.stdout


def prepare(provider):
    source = module(provider)
    terraform(source, "init", "-backend=false", "-lockfile=readonly", "-input=false")
    terraform(source, "validate")
    terraform(source, "test", "-filter=offline.tftest.hcl")


def binding(environment):
    settings = environment["spec"]["virtualization"]
    return {k: settings[k] for k in ("provider", "target", "connectionRef")}


def setup():
    environment, project = wizard()
    provider, vm = inputs(environment, project)
    name = environment["metadata"]["name"]
    folder = LOCAL / name
    identity = STATE / name / "target.json"
    if folder.exists() or identity.exists():
        raise ConfigError("Environment exists. Use doctor to refresh its provider or choose a new name.")
    print(f"Checking {provider} for {vm['endpoint']} offline.")
    prepare(provider)
    folder.mkdir(parents=True)
    identity.parent.mkdir(parents=True, exist_ok=True)
    with identity.open("x") as stream:
        json.dump(binding(environment), stream)
    write(folder / "environment.json", environment)
    write(folder / (vm["name"] + ".vm.json"), project)
    print(f"Saved in {folder}. Review the VM defaults (2 cores, 2048 MiB, 32 GiB) before planning.")
    if provider != "libvirt":
        kind = {"proxmox": "Proxmox user@realm!token=secret",
                "xcpng": "Xen Orchestra token"}.get(provider, "VMware password")
        print(f"{kind} will be requested privately or read from {binding(environment)['connectionRef']}.")
    print(f"Next: bash infra.sh plan {name} {vm['name']}")


def check_plan(plan):
    if plan.get("errored") or plan.get("complete") is False:
        raise ConfigError("Incomplete Terraform plan")
    for change in plan.get("resource_changes", []):
        if change["change"]["actions"] not in (["create"], ["update"], ["read"], ["no-op"]):
            raise ConfigError("Only creation and in-place updates are supported")


def credential_for(settings):
    if settings["provider"] == "libvirt":
        return None
    secret = os.environ.get(settings["connectionRef"])
    if not secret and sys.stdin.isatty():
        secret = getpass.getpass(f"Credential for {settings['target']['endpoint']}: ")
    if not secret:
        raise ConfigError(f"Set {settings['connectionRef']} or use an interactive terminal")
    return secret


def operate(command, environment, project):
    provider, vm = inputs(environment, project)
    name = environment["metadata"]["name"]
    settings = binding(environment)
    base = STATE / name
    if read(base / "target.json") != settings:
        raise ConfigError("Environment target changed. Explicit migration required.")
    if command == "doctor":
        prepare(provider)
        print("Offline validation passed. Network access and credentials remain untested.")
        return

    work = base / vm["name"]
    work.mkdir(mode=0o700, exist_ok=True)
    source = module(provider)
    saved = work / "deploy.tfplan"
    receipt = work / "review.json"
    print(f"{provider} | {vm['endpoint']} | {name}/{vm['name']} | state {work}", flush=True)
    with (work / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        signature = {"vm": vm, "provider": provider,
                     "project": project,
                     "files": {file: digest(source / file) for file in FILES}}
        attempted = work / "apply-attempted"
        if attempted.exists() and not (work / "terraform.tfstate").is_file():
            raise ConfigError("State missing after an apply attempt. Reconcile the target and recover state first.")
        if command == "plan":
            receipt.unlink(missing_ok=True)
            saved.unlink(missing_ok=True)
            for file in FILES:
                shutil.copyfile(source / file, work / file)
            write(work / "guest.tfvars.json", {"vm": vm})
            terraform(work, "init", "-lockfile=readonly", "-input=false",
                      f"-plugin-dir={source / '.terraform/providers'}")
            terraform(work, "plan", "-input=false", "-lock-timeout=30s",
                      "-var-file=guest.tfvars.json", "-out=deploy.tfplan",
                      credential=credential_for(settings))
            check_plan(json.loads(terraform(work, "show", "-json", saved, capture=True)))
            write(receipt, {**signature, "plan": digest(saved)})
            print(f"Review above, then run bash infra.sh apply {name} {vm['name']}")
            return

        if read(receipt) != {**signature, "plan": digest(saved)} or any(
                digest(work / f) != signature["files"][f] for f in FILES):
            raise ConfigError("Inputs, module or plan changed. Plan again.")
        terraform(work, "show", saved)
        expected = f"{name}/{vm['name']}"
        if input(f"Type {expected} to apply this saved plan: ") != expected:
            raise ConfigError("Cancelled")
        secret = credential_for(settings)
        receipt.unlink()
        attempted.touch()
        terraform(work, "apply", "-input=false", "-lock-timeout=30s", saved, credential=secret)
        saved.unlink()
        if project["spec"].get("configuration", {}).get("ansible"):
            print("Ansible requested. Run the managed ansible-playbook with your guest inventory.")


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("setup")
    for action in ("doctor", "plan", "apply"):
        command = commands.add_parser(action)
        command.add_argument("environment")
        command.add_argument("vm")
    args = parser.parse_args()
    try:
        if args.command == "setup":
            return setup()
        validate(args.environment, NAME)
        validate(args.vm, NAME)
        folder = LOCAL / args.environment
        environment = read(folder / "environment.json")
        project = read(folder / (args.vm + ".vm.json"))
        if (environment["metadata"]["name"], project["metadata"]["name"]) != (args.environment, args.vm):
            raise ConfigError("File and document identities disagree")
        operate(args.command, environment, project)
    except (ValueError, OSError, EOFError, KeyError, TypeError, subprocess.SubprocessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
