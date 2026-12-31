import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import ExitStack, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from infra_config import ConfigError
from infra_config import workflow as w
from infra_config.wizard import wizard, inputs


ANSWERS = {
    "proxmox": ["pve.example", "9000", "one", "automatic", "", "shared"],
    "vsphere": ["vc.example", "lab@example.org", "DC", "Cluster", "vm/image", "", "disk"],
    "esxi": ["esxi.example", "local", "", "", "images/linux.iso", "", "disk"],
    "libvirt": ["", "base.qcow2", "", ""],
    "xcpng": ["xo.example", "image", "LAN", "Shared"]
}


def answers(provider):
    return [provider, "demo", "test", *ANSWERS[provider]]


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        folder = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(redirect_stdout(io.StringIO()))
        stack.enter_context(patch.object(w, "LOCAL", folder / "env"))
        stack.enter_context(patch.object(w, "STATE", folder / "state"))
        stack.enter_context(patch.dict(os.environ, {"IA_DEMO_CREDENTIAL": "synthetic"}, clear=True))
        self.work = w.STATE / "demo/test"
        self.calls = []

    def install(self, provider="proxmox"):
        with patch("builtins.input", side_effect=answers(provider)), patch.object(w, "prepare"):
            w.setup()
        folder = w.LOCAL / "demo"
        return w.read(folder / "environment.json"), w.read(folder / "test.vm.json")

    def fake_tf(self, path, command, *args, **kwargs):
        self.calls.append(command)
        if command == "plan":
            (path / "deploy.tfplan").write_bytes(b"plan")
        if command == "apply":
            (path / "terraform.tfstate").write_text("{}")
        if command == "show" and kwargs.get("capture"):
            return json.dumps({"resource_changes": [{"change": {"actions": ["create"]}}]})

    def test_provider_inputs(self):
        for provider in ANSWERS:
            with self.subTest(provider=provider), patch("builtins.input", side_effect=answers(provider)):
                selected, vm = inputs(*wizard())
                self.assertEqual(selected, provider)
                self.assertEqual(vm["cores"], 2)
                self.assertEqual(vm["endpoint"], {
                    "libvirt": "qemu:///system", "proxmox": "https://pve.example:8006",
                    "xcpng": "wss://xo.example", "esxi": "esxi.example", "vsphere": "vc.example"
                }[provider])

    def test_repeat_setup_preserves_files(self):
        self.install()
        with self.assertRaises(ConfigError):
            self.install("esxi")

    def test_target_change_blocked(self):
        env, project = self.install()
        env["spec"]["virtualization"]["target"]["endpoint"] = "different.invalid"
        with self.assertRaisesRegex(ConfigError, "target changed"):
            w.operate("plan", env, project)

    def test_secrets_are_ephemeral(self):
        with patch.dict(os.environ, {"TF_CLI_ARGS": "-destroy", "TF_VAR_other": "bad",
                                    "PROXMOX_VE_INSECURE": "true"}), patch("subprocess.run") as run:
            w.terraform(self.work, "plan", credential="synthetic")
            self.assertNotIn("synthetic", run.call_args.args[0])
            env = run.call_args.kwargs["env"]
            self.assertEqual(env["TF_VAR_credential"], "synthetic")
            self.assertNotIn("TF_CLI_ARGS", env)
            self.assertNotIn("TF_VAR_other", env)
            self.assertNotIn("PROXMOX_VE_INSECURE", env)

    def test_deletion_and_replacement_rejected(self):
        for actions in (["delete"], ["delete", "create"], ["create", "delete"], ["forget"]):
            with self.assertRaises(ConfigError):
                w.check_plan({"resource_changes": [{"change": {"actions": actions}}]})

    def test_plan_and_confirm_once(self):
        pair = self.install()
        with patch.object(w, "terraform", self.fake_tf):
            w.operate("plan", *pair)
            for f in self.work.iterdir():
                self.assertNotIn(b"synthetic", f.read_bytes())
            with patch("builtins.input", return_value="wrong"), self.assertRaises(ConfigError):
                w.operate("apply", *pair)
            self.assertNotIn("apply", self.calls)
            with patch("builtins.input", return_value="demo/test"):
                w.operate("apply", *pair)
            self.assertEqual(self.calls.count("apply"), 1)
            with self.assertRaises(FileNotFoundError):
                w.operate("apply", *pair)
            (self.work / "terraform.tfstate").unlink()
            with self.assertRaisesRegex(ConfigError, "State missing"):
                w.operate("plan", *pair)

    def test_changes_invalidate_plan(self):
        env, project = self.install()
        with patch.object(w, "terraform", self.fake_tf):
            w.operate("plan", env, project)
            project["spec"]["compute"]["cores"] = 4
            with self.assertRaises(ConfigError):
                w.operate("apply", env, project)
            project["spec"]["compute"]["cores"] = 2
            (self.work / "deploy.tfplan").write_bytes(b"changed")
            with self.assertRaises(ConfigError):
                w.operate("apply", env, project)

    def test_failed_replan(self):
        pair = self.install()
        with patch.object(w, "terraform", self.fake_tf):
            w.operate("plan", *pair)
        with patch.object(w, "terraform", side_effect=subprocess.CalledProcessError(1, "init")):
            with self.assertRaises(subprocess.CalledProcessError):
                w.operate("plan", *pair)
        self.assertFalse((self.work / "review.json").exists())

    def test_bad_endpoint_and_placement(self):
        env, project = self.install("esxi")
        s = env["spec"]["virtualization"]
        for endpoint in ("untrusted:65536", "user:pass@host", "https://host?insecure=1"):
            s["target"]["endpoint"] = endpoint
            with self.assertRaises(ConfigError):
                inputs(env, project)
        s["target"]["endpoint"] = "esxi.example"
        project["spec"]["placement"] = {"mode": "fixed", "node": "other"}
        with self.assertRaises(ConfigError):
            inputs(env, project)

    def test_legacy_ova_rejected(self):
        env, project = self.install("esxi")
        env["spec"]["virtualization"]["images"]["base"] = {"ova": "legacy.ova"}
        with self.assertRaisesRegex(ConfigError, "ISO"):
            inputs(env, project)
