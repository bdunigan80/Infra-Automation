"""Integration tests with real plugins and mock providers. No lab credentials."""
import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

from infra_config import workflow as w
from infra_config.wizard import inputs
from test_workflow import ANSWERS, answers


def smoke(profile, folder):
    w.LOCAL = folder / "config"
    w.STATE = folder / "state"
    with patch("builtins.input", side_effect=answers(profile)):
        w.setup()
    env = w.read(w.LOCAL / "demo/environment.json")
    project = w.read(w.LOCAL / "demo/test.vm.json")
    provider, values = inputs(env, project)
    assert provider == profile
    source = w.module(profile)
    # Exercise the real deployment init with the selected provider mirror.
    # Intercept the plan before Terraform can contact a target.
    real = w.terraform

    class StopBeforePlan(Exception):
        pass

    def isolated(path, command, *args, **kwargs):
        if command == "init":
            return real(path, command, *args, **kwargs)
        assert command == "plan"
        assert w.read(path / "guest.tfvars.json") == {"vm": values}
        tf_provider = {"esxi": "vsphere", "xcpng": "xenorchestra"}.get(profile, profile)
        mock = (source / "offline.tftest.hcl").read_text().split('run "offline"')[0]
        assert f'mock_provider "{tf_provider}"' in mock
        fixture = mock + 'run "wizard" {\n  command = plan\n  variables {\n'
        if profile != "libvirt":
            fixture += '    credential = "synthetic"\n'
        fixture += '    vm = ' + json.dumps(values) + '\n  }\n}\n'
        (path / "wizard.tftest.hcl").write_text(fixture)
        real(path, "test", "-no-color", "-filter=wizard.tftest.hcl")
        raise StopBeforePlan()

    with patch.object(w, "terraform", isolated), patch.dict(os.environ, {"IA_DEMO_CREDENTIAL": "synthetic"}):
        try:
            w.operate("plan", env, project)
        except StopBeforePlan:
            return
    raise AssertionError("Expected offline plan")


if __name__ == "__main__":
    os.umask(0o077)
    for name in ANSWERS:
        with tempfile.TemporaryDirectory(prefix="ia-smoke-") as temp:
            smoke(name, Path(temp))
