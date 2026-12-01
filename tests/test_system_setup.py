from pathlib import Path
import tempfile
import unittest

from install.system_setup import _known_greeter_config


class GreeterUpgradeTests(unittest.TestCase):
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