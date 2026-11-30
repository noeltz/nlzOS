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
        self.assertIn("every listed profile", result.stdout)

    def test_personal_tools_flag_requires_user_config_module(self):
        with redirect_stderr(io.StringIO()) as output:
            result = installer_main.main(["--include-personal-tools", "--module", "session"])
        self.assertEqual(result, 2)
        self.assertIn("only with --module user-config", output.getvalue())

    def test_base_profile_contains_brave_without_per_install_flag(self):
        root = Path(__file__).resolve().parents[1]
        sources = installer_main.load_sources(root / "packages/sources.toml")
        manifest = installer_main.inspect_manifest(root / "packages/manifest.toml", sources)
        self.assertIn("brave-origin", installer_main._selected_external_sources(manifest, {"base"}))
        self.assertIn("brave-origin", dict(installer_main.selected_packages(manifest, set())))

    def test_repository_scope_comes_from_listed_packages(self):
        root = Path(__file__).resolve().parents[1]
        sources = installer_main.load_sources(root / "packages/sources.toml")
        manifest = installer_main.inspect_manifest(root / "packages/manifest.toml", sources)
        selected = dict(installer_main.selected_packages(manifest, set()))
        external = set(installer_main._selected_external_sources(manifest, {"base"}))
        from package_resolver import profile_repository_aliases
        official = ("download.opensuse.org-oss", "download.opensuse.org-non-oss",
                    "download.opensuse.org-tumbleweed")
        self.assertEqual(profile_repository_aliases(tuple(selected.items()), official, external), external)

    def test_personal_tools_flag_is_forwarded_only_to_user_bootstrap(self):
        with patch("main.os.getuid", return_value=os.getuid() or 1000), \
             patch("config.pwd.getpwuid") as account, \
             patch("main.pwd.getpwuid") as main_account, \
             patch("main._configure_user", return_value="complete") as configure, \
             patch("main._finish_desktop", return_value=0), \
             redirect_stdout(io.StringIO()):
            account.return_value.pw_name = "owner"
            main_account.return_value.pw_dir = "/home/owner"
            result = installer_main.main(["--module", "user-config", "--include-personal-tools"])
        self.assertEqual(result, 0)
        self.assertTrue(configure.call_args.kwargs["include_personal_tools"])

    def test_valid_input_stops_before_any_installation(self):
        with patch("main.os.getuid", return_value=1000), \
             patch("config.pwd.getpwuid") as account, \
             patch("main.shutil.which", side_effect=lambda name: None if name == "zypper" else "/usr/bin/sudo"), \
             redirect_stdout(io.StringIO()) as inventory, \
             redirect_stderr(io.StringIO()) as output:
            account.return_value.pw_name = "owner"
            result = installer_main.main(["--module", "packages"])
        self.assertEqual(result, 3)
        self.assertIn("The packages module requires zypper and sudo", output.getvalue())
        self.assertEqual(inventory.getvalue(), "")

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
        self.assertIn("Preflight evidence", output.getvalue())
        self.assertIn("UEFI: unknown", output.getvalue())
        self.assertIn("current namespace", output.getvalue())

    def test_preflight_does_not_duplicate_zypper_signature_verification(self):
        evidence = BasicEvidence("x86_64", False, True, "systemd-boot", False, True)
        storage = StorageEvidence("/dev/root", "/dev/root", [], [], [], {}, {})
        snapshots = SnapshotEvidence(1, True, True, True, True, True, True, True)
        session = MagicMock(terminal=True)
        session.authorize.return_value = True
        with patch("main.os.getuid", return_value=1000), \
             patch("config.pwd.getpwuid") as account, \
             patch("main.collect_basic", return_value=evidence), \
             patch("main.PrivilegeSession", return_value=session), \
             patch("main.collect_storage", return_value=storage), \
             patch("main.classify_storage", return_value=True), \
             patch("main.collect_snapshots", return_value=snapshots), \
             patch("main.collect_network") as network, \
             patch("main.shutil.which", return_value="/usr/bin/tool"), \
             redirect_stdout(io.StringIO()) as output, \
             redirect_stderr(io.StringIO()):
            account.return_value.pw_name = "owner"
            network.return_value.networkmanager_active = True
            network.return_value.source_reachability = {
                "dux-dms": True, "dux-repo": True, "brave-origin": False,
            }
            result = installer_main.main(["--module", "preflight"])
        self.assertEqual(result, 0)
        self.assertIn("Required baseline, network and installer prerequisites: ready", output.getvalue())

    def test_preflight_reachability_does_not_download_source_keys(self):
        evidence = BasicEvidence("x86_64", False, True, "systemd-boot", False, True)
        storage = StorageEvidence("/dev/root", "/dev/root", [], [], [], {}, {})
        snapshots = SnapshotEvidence(1, True, True, True, True, True, True, True)
        session = MagicMock(terminal=True)
        session.authorize.return_value = True
        with patch("main.os.getuid", return_value=1000), \
             patch("config.pwd.getpwuid") as account, \
             patch("main.collect_basic", return_value=evidence), \
             patch("main.PrivilegeSession", return_value=session), \
             patch("main.collect_storage", return_value=storage), \
             patch("main.classify_storage", return_value=True), \
             patch("main.collect_snapshots", return_value=snapshots), \
             patch("main.collect_network") as network, \
             patch("main.shutil.which", return_value="/usr/bin/tool"), \
             redirect_stdout(io.StringIO()) as output, \
             redirect_stderr(io.StringIO()):
            account.return_value.pw_name = "owner"
            network.return_value.networkmanager_active = True
            network.return_value.source_reachability = {
                "dux-dms": True, "dux-repo": True, "brave-origin": False,
            }
            result = installer_main.main(["--module", "preflight"])
        self.assertEqual(result, 0)
        self.assertIn("brave-origin HTTPS metadata reachable: no", output.getvalue())

    def test_user_config_stops_until_package_module_is_verified(self):
        with patch("main.os.getuid", return_value=os.getuid() or 1000), \
             patch("config.pwd.getpwuid") as account, \
             patch("main.pwd.getpwuid") as main_account, \
             redirect_stderr(io.StringIO()) as output:
            account.return_value.pw_name = "owner"
            main_account.return_value.pw_dir = "/home/owner"
            result = installer_main.main(["--module", "user-config"])
        self.assertEqual(result, 3)
        self.assertIn("User configuration unavailable:", output.getvalue())
        self.assertNotIn("system setup", output.getvalue().lower())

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
             redirect_stdout(io.StringIO()) as output, \
             redirect_stderr(io.StringIO()):
            account.return_value.pw_name = "owner"
            network.return_value.networkmanager_active = None
            network.return_value.source_reachability = {"dux-dms": None, "dux-repo": None, "brave-origin": None}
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
