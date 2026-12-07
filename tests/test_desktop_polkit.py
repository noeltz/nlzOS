import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "03_desktop.sh"


class DesktopPolkitTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.log = self.root / "commands.log"
        self.agent = self.root / "usr/libexec/polkit-kde-authentication-agent-1"
        self.unit = self.root / "usr/lib/systemd/user/plasma-polkit-agent.service"
        self.link = self.root / "etc/systemd/user/niri.service.wants/plasma-polkit-agent.service"

        for path in [
            "usr/bin/tuigreet", "usr/bin/noctalia", "usr/bin/niri-session",
            "usr/lib/systemd/user/niri.service",
            "usr/share/wayland-sessions/niri.desktop",
            "usr/libexec/polkit-kde-authentication-agent-1",
            "usr/lib/systemd/user/plasma-polkit-agent.service",
        ]:
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.touch()
            target.chmod(0o755)

        source = SCRIPT.read_text()
        source = source.replace("/usr/bin/python3.13", "__TEST_PYTHON__")
        source = source.replace("/usr/", str(self.root / "usr") + "/")
        source = source.replace("/etc/", str(self.root / "etc") + "/")
        source = source.replace("/var/cache/", str(self.root / "var/cache") + "/")
        source = source.replace("__TEST_PYTHON__", sys.executable)
        self.script = self.root / "desktop.sh"
        self.script.write_text(source)

        self.stub("getent", 'exit 0')
        self.stub("id", '/usr/bin/id -u')
        self.stub("runuser", 'test -w "${@: -1}"')
        self.stub("install", 'mkdir -p "${@: -1}"')
        self.stub("rpm", 'exit "${RPM_STATUS:-1}"')
        self.stub("systemctl", '''
case "$*" in
  "show --property=Id --value display-manager.service") echo greetd.service ;;
  "get-default") echo graphical.target ;;
  "is-enabled greetd.service") echo enabled ;;
  "--global add-wants niri.service plasma-polkit-agent.service")
    [ "${SYSTEMCTL_FAIL:-0}" = 0 ] || exit 1
    mkdir -p "$(dirname "$AGENT_LINK")"
    ln -s "$AGENT_UNIT" "$AGENT_LINK" ;;
  *) exit 1 ;;
esac
''')

    def stub(self, name, body):
        path = self.bin / name
        path.write_text('#!/bin/bash\nprintf "%s\\n" "' + name + ' $*" >> "$COMMAND_LOG"\n' + body + '\n')
        path.chmod(0o755)

    def run_script(self, *args, **env):
        environment = os.environ.copy()
        environment.update({
            "PATH": str(self.bin) + os.pathsep + os.defpath,
            "COMMAND_LOG": str(self.log),
            "AGENT_LINK": str(self.link),
            "AGENT_UNIT": str(self.unit),
            "INSTALLER_ACTIVE_PROFILES": "desktop",
        })
        environment.update(env)
        return subprocess.run(["bash", str(self.script), *args], env=environment,
                              capture_output=True, text=True)

    def commands(self):
        return self.log.read_text().splitlines() if self.log.exists() else []

    def add_wants(self):
        return [line for line in self.commands() if "--global add-wants" in line]

    def test_fresh_install_creates_dependency(self):
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(self.link.is_symlink())
        self.assertEqual(self.link.resolve(), self.unit)
        self.assertEqual(len(self.add_wants()), 1)
        self.assertIn("KDE Polkit agent configured", result.stdout)

    def test_repeat_preserves_dependency_without_systemctl_mutation(self):
        first = self.run_script()
        self.assertEqual(first.returncode, 0, first.stderr)
        second = self.run_script()
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(self.link.resolve(), self.unit)
        self.assertEqual(len(self.add_wants()), 1)

    def test_greeter_remembers_username_and_session(self):
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        config = (self.root / "etc/greetd/config.toml").read_text()
        self.assertIn("--time --remember --remember-session --cmd", config)
        self.assertTrue((self.root / "var/cache/tuigreet").is_dir())

    def test_previous_managed_greeter_is_migrated(self):
        first = self.run_script()
        self.assertEqual(first.returncode, 0, first.stderr)
        config = self.root / "etc/greetd/config.toml"
        previous = config.read_text().replace(" --remember --remember-session", "")
        config.write_text(previous)
        check = self.run_script("--check")
        self.assertEqual(check.returncode, 0, check.stderr)
        self.assertEqual(config.read_text(), previous)
        result = self.run_script()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--remember --remember-session", config.read_text())

    def test_custom_greeter_is_not_replaced(self):
        config = self.root / "etc/greetd/config.toml"
        config.parent.mkdir(parents=True)
        config.write_text('[default_session]\ncommand = "custom"\nuser = "greeter"\n')
        original = config.read_text()
        result = self.run_script("--check")
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(config.read_text(), original)

    def test_symlink_cache_is_rejected(self):
        cache = self.root / "var/cache/tuigreet"
        cache.parent.mkdir(parents=True)
        cache.symlink_to(self.root, target_is_directory=True)
        result = self.run_script()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("is a symlink", result.stderr)
        self.assertTrue(cache.is_symlink())

    def test_missing_or_nonexecutable_assets_fail_before_mutation(self):
        for asset, action, message in [
            (self.agent, "missing", "agent executable is missing"),
            (self.agent, "nonexecutable", "agent executable is missing"),
            (self.unit, "missing", "agent user service is missing"),
        ]:
            with self.subTest(asset=asset, action=action):
                if action == "missing":
                    asset.unlink()
                else:
                    asset.chmod(0o644)
                result = self.run_script()
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertFalse(self.link.exists())
                self.assertEqual(self.add_wants(), [])
                asset.touch()
                asset.chmod(0o755)

    def test_systemctl_failure_stops_setup(self):
        result = self.run_script(SYSTEMCTL_FAIL="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Could not attach the KDE Polkit agent", result.stderr)
        self.assertEqual(len(self.add_wants()), 1)
        self.assertFalse(self.link.exists())
        self.assertFalse((self.root / "etc/greetd/config.toml").exists())

    def test_gnome_installed_skips_kde_even_when_assets_missing(self):
        self.agent.unlink()
        self.unit.unlink()
        result = self.run_script(RPM_STATUS="0")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Existing GNOME Polkit agent retained", result.stdout)
        self.assertFalse(self.link.exists())
        self.assertEqual(self.add_wants(), [])

    def test_desktop_disabled_exits_without_commands(self):
        result = self.run_script(INSTALLER_ACTIVE_PROFILES="cli")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.commands(), [])
        self.assertFalse(self.link.exists())

    def test_check_is_read_only_and_skips_polkit(self):
        self.agent.unlink()
        before = {p.relative_to(self.root) for p in self.root.rglob("*")}
        result = self.run_script("--check")
        after = {p.relative_to(self.root) for p in self.root.rglob("*")}
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(before, after)
        self.assertEqual(self.commands(), [])
        self.assertFalse(self.link.exists())


if __name__ == "__main__":
    unittest.main()
