from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from install.system_setup import SystemSetupError, _install_greeter_configs, _known_greeter_config


class GreeterUpgradeTests(unittest.TestCase):
    def test_second_target_conflict_prevents_all_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "desired"
            source.write_text("new contents")
            first = root / "config.toml"
            first.write_text("original config")
            second = root / "niri.kdl"
            second.write_text("local edit")
            second.with_name("niri.kdl.nlzos-original").write_text("original niri")
            run = Mock()
            with self.assertRaisesRegex(SystemSetupError, "changed after"):
                _install_greeter_configs(((source, first), (source, second)), "sudo", run)
            run.assert_not_called()
            self.assertEqual(first.read_text(), "original config")

    def test_exact_previous_config_can_upgrade_but_local_edits_cannot(self):
        source = Path(__file__).resolve().parents[1] / "config/system/greeter-niri.kdl"
        previous, separator, _ = source.read_bytes().partition(b"\nhotkey-overlay {")
        self.assertTrue(separator)
        with tempfile.TemporaryDirectory() as directory:
            live = Path(directory) / "niri.kdl"
            backup = live.with_suffix(".original")
            backup.write_bytes(b"original local configuration\n")
            live.write_bytes(backup.read_bytes())
            self.assertTrue(_known_greeter_config(source, live, backup))
            live.write_bytes(previous)
            self.assertTrue(_known_greeter_config(source, live, backup))
            live.write_bytes(previous + b"// local edit\n")
            self.assertFalse(_known_greeter_config(source, live, backup))