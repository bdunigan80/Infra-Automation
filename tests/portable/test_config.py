import json
import unittest
from pathlib import Path

from infra_config import ConfigError, resolve, validate, SCHEMAS
from infra_config.__main__ import read, unique


def example(name):
    return read(Path(__file__).resolve().parents[2] / "examples" / "portable" / (name + ".json"))


class PortableConfigTests(unittest.TestCase):
    def setUp(self):
        self.env = example("proxmox")
        self.vm = example("vm")
        self.cluster = example("kubernetes")
        self.app = example("app")

    def test_same_project_different_providers(self):
        for provider, expected in {
            "proxmox": ("template_id", 9010), "libvirt": ("pool", "default"),
            "vsphere": ("template", "Templates/ubuntu-24"),
            "esxi": ("ova", "images/ubuntu.ova"),
            "xcpng": ("storage_repository", "Local storage")
        }.items():
            with self.subTest(provider=provider):
                result = resolve(example(provider), self.vm)
                self.assertEqual(result["provider"], provider)
                self.assertEqual(result["native"][expected[0]], expected[1])
                self.assertTrue(result["offline"])

    def test_independent_cluster(self):
        result = resolve(self.cluster, self.app)
        self.assertEqual(result["native"]["storageClasses"]["data"], "standard-rwo")
        self.assertEqual(result["native"]["exposure"], "ingress")
        with self.assertRaises(ConfigError):
            resolve(self.cluster, self.vm)
        with self.assertRaises(ConfigError):
            resolve(self.env, self.app)

    def test_optional_cluster_features(self):
        del self.cluster["spec"]["kubernetes"]["exposure"]
        with self.assertRaisesRegex(ConfigError, "exposure integration"):
            resolve(self.cluster, self.app)
        del self.app["spec"]["exposure"]
        del self.cluster["spec"]["kubernetes"]["storageClasses"]
        with self.assertRaisesRegex(ConfigError, "storageClasses"):
            resolve(self.cluster, self.app)
        del self.app["spec"]["storage"]
        self.assertNotIn("exposure", resolve(self.cluster, self.app)["native"])

    def test_modes(self):
        for settings in [{"mode": "disabled"}, {"mode": "discover", "context": "test"}]:
            self.cluster["spec"]["kubernetes"] = settings
            validate(self.cluster, SCHEMAS["Environment"])
            with self.assertRaisesRegex(ConfigError, "use-existing"):
                resolve(self.cluster, self.app)

    def test_placement(self):
        self.vm["spec"]["placement"] = {"mode": "automatic"}
        resolve(self.env, self.vm)
        with self.assertRaisesRegex(ConfigError, "Automatic placement"):
            resolve(example("libvirt"), self.vm)

    def test_environment_binding(self):
        self.env["metadata"]["name"] = "different"
        with self.assertRaisesRegex(ConfigError, "different environment"):
            resolve(self.env, self.vm)

    def test_unknown_mapping(self):
        for key in ("images", "storage", "networks"):
            env = example("proxmox")
            env["spec"]["virtualization"][key] = {}
            with self.assertRaisesRegex(ConfigError, key):
                resolve(env, self.vm)

    def test_invalid_provider_configuration(self):
        for key, value in [("password", "fake"), ("connectionRef", "inline:value"),
                           ("provider", "other"), ("provider", "esxi")]:
            env = example("proxmox")
            env["spec"]["virtualization"][key] = value
            with self.assertRaises(ConfigError) as error:
                resolve(env, self.vm)
            self.assertNotIn("fake", str(error.exception))

    def test_strict_types(self):
        for value in (True, 0, 65536, "80"):
            self.app["spec"]["service"]["port"] = value
            with self.assertRaises(ConfigError):
                resolve(self.cluster, self.app)

    def test_duplicate_key(self):
        with self.assertRaises(ConfigError):
            json.loads('{"name":1,"name":2}', object_pairs_hook=unique)
