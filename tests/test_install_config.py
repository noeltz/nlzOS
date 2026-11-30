"""Checks for the public installer configuration contract (INST-02)."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

from install.config import ConfigError, InstallConfig, load_config


class InstallConfigTests(unittest.TestCase):
    def setUp(self):
        lookup = patch("install.config.pwd.getpwuid", return_value=SimpleNamespace(pw_name="owner"))
        lookup.start()
        self.addCleanup(lookup.stop)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "install.toml"

    def from_toml(self, source):
        self.path.write_text(source, encoding="utf-8")
        return load_config(self.path, real_uid=1000)

    def test_defaults_and_valid_config(self):
        self.assertEqual(load_config(None, real_uid=1000), InstallConfig(user="owner"))
        self.assertEqual(
            self.from_toml('schema_version = 1\nuser = "owner"\npackman_essentials = true\nflatpak_fallback = false\n'),
            InstallConfig(user="owner", packman_essentials=True, flatpak_fallback=False),
        )

    def test_invalid_configs_are_rejected(self):
        examples = (
            "", 'schema_version = 2', 'schema_version = true',
            'schema_version = 1\nunknown = 1',
            'schema_version = 1\n[section]\nvalue = 1',
            'schema_version = 1\npackman_essentials = 1',
            'schema_version = 1\nflatpak_fallback = "false"',
            'schema_version = 1\nuser = "someone-else"',
            'schema_version = 1\nschema_version = 1',
        )
        for source in examples:
            with self.subTest(source=source), self.assertRaises(ConfigError):
                self.from_toml(source)

    def test_root_and_unreadable_file_are_rejected(self):
        with self.assertRaises(ConfigError):
            load_config(None, real_uid=0)
        with self.assertRaises(ConfigError):
            load_config(self.path, real_uid=1000)

    def test_missing_account_is_rejected(self):
        with patch("install.config.pwd.getpwuid", side_effect=KeyError), self.assertRaises(ConfigError):
            load_config(None, real_uid=1000)


if __name__ == "__main__":
    unittest.main()
