"""Exercise the Bash gate and installer orchestration boundary."""

from contextlib import redirect_stderr, redirect_stdout
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
ENTRY = ROOT / "install" / "install.sh"
sys.path.insert(0, str(ROOT / "install"))
import main as installer_main


class InstallerEntryTests(unittest.TestCase):
    def test_noninteractive_system_setup_stops_without_prompt_or_commands(self):
        with patch("builtins.input") as prompt, patch("main.subprocess.run") as run, \
             redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()) as errors:
            self.assertEqual(installer_main._finish_system(ROOT, terminal=False), 7)
        prompt.assert_not_called()
        run.assert_not_called()
        self.assertEqual(output.getvalue(), "")
        self.assertIn("Greeter setup needs an interactive terminal", errors.getvalue())

    def test_module_boundaries_and_default_finish_order(self):
        config = SimpleNamespace(user="owner", profiles=frozenset())
        events = []
        with patch("main.load_config", return_value=config), \
             patch("main.platform.system", return_value="Linux"), \
             patch("main.platform.machine", return_value="x86_64"), \
             patch("main.platform.freedesktop_os_release", return_value={"ID": "opensuse-tumbleweed"}), \
             patch("main._configure_session", side_effect=lambda: events.append("session") or "ok"), \
             patch("main.prepare_greetd", side_effect=lambda *a, **k: events.append("system") or "ok"), \
             patch("main.sys.stdin.isatty", return_value=True), \
             redirect_stdout(io.StringIO()) as output, patch("builtins.input", return_value="no"):
            output.isatty = lambda: True
            self.assertEqual(installer_main.main(["--module", "session"]), 0)
            self.assertEqual(events, ["session"])
            events.clear()
            self.assertEqual(installer_main.main(["--module", "system"]), 0)
            self.assertEqual(events, ["system"])
            events.clear()
            self.assertEqual(installer_main._finish_desktop(ROOT, terminal=True), 0)
            self.assertEqual(events, ["session", "system"])

    def test_unsupported_host_stops_before_module_work(self):
        with patch("main.load_config", return_value=SimpleNamespace()), \
             patch("main.platform.machine", return_value="aarch64"), \
             patch("main._configure_session") as session, redirect_stderr(io.StringIO()) as err:
            self.assertEqual(installer_main.main(["--module", "session"]), 3)
            session.assert_not_called()
            self.assertIn("openSUSE Tumbleweed on x86_64", err.getvalue())

    def test_repository_failure_is_reported(self):
        failure = SimpleNamespace(alias="example", state="blocked", detail="conflicting URL")
        with patch("main.load_config", return_value=SimpleNamespace(profiles=frozenset())), \
             patch("main.platform.system", return_value="Linux"), \
             patch("main.platform.machine", return_value="x86_64"), \
             patch("main.platform.freedesktop_os_release", return_value={"ID": "opensuse-tumbleweed"}), \
             patch("main.load_sources", return_value=(SimpleNamespace(name="example"),)), \
             patch("main.inspect_manifest"), \
             patch("main.selected_packages", return_value=(("example", "example"),)), \
             patch("main.shutil.which", return_value="/bin/tool"), \
             patch("main.sys.stdin.isatty", return_value=True), \
             patch("main.sys.stdout.isatty", return_value=True), \
             patch("main.subprocess.run", return_value=SimpleNamespace(returncode=0, stdout="")), \
             patch("main.parse_repository_table", return_value=()), \
             patch("main.reconcile_repositories", return_value=(failure,)), \
             patch("main.run_package_module") as packages, redirect_stderr(io.StringIO()) as err:
            self.assertEqual(installer_main.main(["--module", "packages"]), 3)
            self.assertIn("example (blocked): conflicting URL", err.getvalue())
            packages.assert_not_called()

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
        self.assertIn("Base is always included", " ".join(result.stdout.split()))

    def test_personal_tools_flag_requires_user_config_module(self):
        with redirect_stderr(io.StringIO()) as output:
            result = installer_main.main(["--include-personal-tools", "--module", "session"])
        self.assertEqual(result, 2)
        self.assertIn("valid only with user-config/default flow", output.getvalue())

    def test_base_profile_contains_brave_without_per_install_flag(self):
        root = Path(__file__).resolve().parents[1]
        sources = installer_main.load_sources(root / "packages/sources.toml")
        manifest = installer_main.inspect_manifest(root / "packages/manifest.toml", sources)
        self.assertIn("brave-origin", installer_main.external_repositories(installer_main.selected_packages(manifest, {"base"})))
        self.assertIn("brave-origin", dict(installer_main.selected_packages(manifest, set())))

    def test_repository_scope_comes_from_listed_packages(self):
        root = Path(__file__).resolve().parents[1]
        sources = installer_main.load_sources(root / "packages/sources.toml")
        manifest = installer_main.inspect_manifest(root / "packages/manifest.toml", sources)
        self.assertEqual(installer_main.external_repositories(installer_main.selected_packages(manifest, set())),
                         {"brave-origin", "dux-dms", "dux-repo", "nlzOS-packages"})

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

    def test_package_outcome_controls_default_flow(self):
        for code in (0, 3, 6, 7):
            events = []
            with self.subTest(code=code), \
                 patch("main.load_config", return_value=SimpleNamespace(user="owner", profiles=frozenset())), \
                 patch("main.load_sources", return_value=()), \
                 patch("main.inspect_manifest"), \
                 patch("main.selected_packages", return_value=()), \
                 patch("main.shutil.which", return_value="/usr/bin/tool"), \
                 patch("main.sys.stdin.isatty", return_value=True), \
                 patch("main.sys.stdout", new_callable=io.StringIO) as output, \
                 patch("main.subprocess.run", return_value=SimpleNamespace(returncode=0, stdout="")), \
                 patch("main.parse_repository_table", return_value=()), \
                 patch("main.reconcile_repositories", return_value=()), \
                 patch("main.run_package_module", side_effect=lambda *a, **k: events.append("packages") or SimpleNamespace(exit_code=code, messages=())), \
                 patch("main.install_onlyoffice", side_effect=lambda: events.append("office") or (True, "ok")) as office, \
                 patch("main._configure_user", side_effect=lambda *a, **k: events.append("user") or "complete") as user, \
                 patch("main._configure_session", side_effect=lambda: events.append("session") or "ok"), \
                 patch("main.prepare_greetd", side_effect=lambda *a, **k: events.append("system") or "ok"), \
                 patch("builtins.input", return_value="no"):
                output.isatty = lambda: True
                self.assertEqual(installer_main.main([]), code)
                self.assertEqual(office.called, code == 0)
                self.assertEqual(user.called, code == 0)
                self.assertEqual(events, ["packages", "office", "user", "session", "system"] if code == 0 else ["packages"])

    def test_user_source_is_not_prepared_before_base_verification(self):
        config = SimpleNamespace(user="owner", profiles=frozenset())
        with patch("main.query_rpm", return_value=SimpleNamespace(state="unknown")), \
             patch("main.prepare_dotfiles_source") as source:
            with self.assertRaisesRegex(installer_main.UserConfigError, "Required base packages"):
                installer_main._configure_user(ROOT, config)
            source.assert_not_called()


if __name__ == "__main__":
    unittest.main()
