"""Exercise the Bash gate and the currently non-mutating CLI boundary."""

from contextlib import redirect_stderr, redirect_stdout
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch


ROOT = Path(__file__).resolve().parents[1]
ENTRY = ROOT / "install" / "install.sh"
sys.path.insert(0, str(ROOT / "install"))
import main as installer_main
from evidence import BasicEvidence
from storage_discovery import StorageEvidence
from snapshots import SnapshotEvidence


class InstallerEntryTests(unittest.TestCase):
    def test_missing_or_unusable_python_fails_before_parsing_config(self):
        with tempfile.TemporaryDirectory() as directory:
            env = dict(os.environ, PATH=directory)
            for fake in (None, "#!/bin/sh\nexit 1\n"):
                if fake is not None:
                    executable = Path(directory) / "python3"
                    executable.write_text(fake, encoding="utf-8")
                    executable.chmod(0o755)
                result = subprocess.run(
                    ["/bin/bash", str(ENTRY), "--config", "/does/not/exist"],
                    env=env, capture_output=True, text=True, check=False,
                )
                self.assertEqual(result.returncode, 3)
                self.assertIn("Python 3.11", result.stderr)
                self.assertNotIn("TOML configuration", result.stderr)

    def test_help_works_from_another_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                ["/bin/bash", str(ENTRY), "--help"], cwd=directory,
                capture_output=True, text=True, check=False,
            )
        self.assertEqual(result.returncode, 0)
        self.assertIn("--config", result.stdout)
        self.assertIn("--module", result.stdout)

    def test_valid_input_stops_before_any_installation(self):
        with patch("main.os.getuid", return_value=1000), \
             patch("config.pwd.getpwuid") as account, \
             patch("main.query_rpm", return_value=SimpleNamespace(state="unknown")), \
             redirect_stdout(io.StringIO()) as inventory, \
             redirect_stderr(io.StringIO()) as output:
            account.return_value.pw_name = "owner"
            result = installer_main.main(["--module", "packages"])
        self.assertEqual(result, 3)
        self.assertIn("no installation was attempted", output.getvalue())
        self.assertIn("niri: unknown", inventory.getvalue())
        self.assertIn("brave-origin: unknown (optional", inventory.getvalue())
        self.assertIn("dux-qt-base: unknown (conditional", inventory.getvalue())

    def test_partial_preflight_reports_unknown_and_still_stops(self):
        evidence = BasicEvidence("x86_64", True, None, None, None, True)
        with patch("main.os.getuid", return_value=1000), \
             patch("config.pwd.getpwuid") as account, \
             patch("main.collect_basic", return_value=evidence), \
             patch("main.collect_storage", return_value=StorageEvidence(None, None, [], None, None)), \
             patch("main.collect_snapshots", return_value=SnapshotEvidence(None, None, None, None, None, None, None, None)), \
             redirect_stdout(io.StringIO()) as output, \
             redirect_stderr(io.StringIO()):
            account.return_value.pw_name = "owner"
            result = installer_main.main(["--module", "preflight"])
        self.assertEqual(result, 3)
        self.assertIn("partial", output.getvalue())
        self.assertIn("UEFI: unknown", output.getvalue())
        self.assertIn("current namespace", output.getvalue())

    def test_user_config_stops_until_package_module_is_verified(self):
        with patch("main.os.getuid", return_value=os.getuid() or 1000), \
             patch("config.pwd.getpwuid") as account, \
             patch("main.pwd.getpwuid") as main_account, \
             redirect_stderr(io.StringIO()) as output:
            account.return_value.pw_name = "owner"
            main_account.return_value.pw_dir = "/home/owner"
            result = installer_main.main(["--module", "user-config"])
        self.assertEqual(result, 3)
        self.assertIn("Package module prerequisites have not been verified", output.getvalue())

    def test_host_preflight_asks_for_terminal_authorization(self):
        evidence = BasicEvidence("x86_64", False, True, None, None, True)
        session = MagicMock(terminal=True)
        session.authorize.return_value = True
        with patch("main.os.getuid", return_value=1000), \
             patch("config.pwd.getpwuid") as account, \
             patch("main.collect_basic", return_value=evidence), \
             patch("main.PrivilegeSession", return_value=session), \
             patch("main.collect_storage", return_value=StorageEvidence(None, None, [], None, None)), \
             patch("main.classify_storage", return_value=None), \
             patch("main.collect_snapshots", return_value=SnapshotEvidence(None, None, None, None, None, None, None, None)), \
             patch("main.collect_network") as network, \
             patch("main.verify_source") as verify, \
             redirect_stdout(io.StringIO()) as output, \
             redirect_stderr(io.StringIO()):
            account.return_value.pw_name = "owner"
            network.return_value.networkmanager_active = None
            network.return_value.source_reachability = {"dux-dms": None, "dux-repo": None, "brave-origin": None}
            verify.return_value.fingerprint_matches = None
            verify.return_value.metadata_signature_valid = None
            verify.return_value.detail = "unknown"
            result = installer_main.main(["--module", "preflight"])
        self.assertEqual(result, 3)
        session.authorize.assert_called_once_with()
        self.assertIn("sudo authorization: yes", output.getvalue())
        self.assertIn("read-only preflight checks use sudo", output.getvalue())

    def test_invalid_configuration_fails_before_module_work(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.toml"
            path.write_text('schema_version = 1\nunknown = true\n', encoding="utf-8")
            with patch("main.os.getuid", return_value=1000), \
                 patch("config.pwd.getpwuid") as account, \
                 redirect_stderr(io.StringIO()) as output:
                account.return_value.pw_name = "owner"
                result = installer_main.main(["--config", str(path)])
        self.assertEqual(result, 2)
        self.assertIn("Unknown configuration keys", output.getvalue())


if __name__ == "__main__":
    unittest.main()
