"""Validate the initial desktop source with installed native tools when available."""

import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import tomllib
import unittest
from types import SimpleNamespace

from install.components import load_component_manifest, select_component_targets
from install.package_manifest import PROFILES, inspect_manifest, selected_packages
from install.sources import load_sources


DOTFILES = Path(__file__).resolve().parents[2] / "dotfiles"


class DesktopSourceTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("niri") and (DOTFILES / "dot_config/niri/config.kdl").is_file(),
                         "niri or local dotfiles checkout unavailable")
    def test_niri_accepts_base_configuration(self):
        result = subprocess.run(
            ("niri", "validate", "--config", str(DOTFILES / "dot_config/niri/config.kdl")),
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    @unittest.skipUnless(shutil.which("chezmoi") and DOTFILES.is_dir(),
                         "chezmoi or local dotfiles checkout unavailable")
    def test_chezmoi_renders_search_and_excludes_readme(self):
        with tempfile.TemporaryDirectory(prefix="nlzos-dotfiles-test-") as temp:
            root = Path(temp)
            destination = root / "target"
            destination.mkdir()
            config = root / "config.toml"
            config.write_text("")
            environment = dict(os.environ, XDG_CONFIG_HOME=str(root / "config"),
                               XDG_CACHE_HOME=str(root / "cache"), XDG_STATE_HOME=str(root / "state"))
            project = Path(__file__).resolve().parents[1]
            packages = inspect_manifest(project / "packages/manifest.toml",
                                        load_sources(project / "packages/sources.toml"))
            components = load_component_manifest(project / "config/components.toml",
                                                 set(dict(selected_packages(packages, set(PROFILES)))), set(PROFILES))
            targets = select_component_targets(components, set(), lambda _: SimpleNamespace(state="installed"))
            managed = subprocess.run(
                ("chezmoi", "--source", str(DOTFILES), "--destination", str(destination),
                 "--config", str(config), "managed"),
                env=dict(environment, NLZOS_DESKTOP="0"), capture_output=True, text=True, check=True,
            )
            self.assertNotIn(".config/environment.d/60-nlzos.conf", managed.stdout.splitlines())
            self.assertIn(".zshrc", managed.stdout.splitlines())
            environment["NLZOS_DESKTOP"] = "1"
            for target in targets:
                (destination / target).parent.mkdir(parents=True, exist_ok=True)
            result = subprocess.run(
                ("chezmoi", "--source", str(DOTFILES), "--destination", str(destination),
                 "--config", str(config), "--cache", str(root / "cache"), "apply", "--",
                 *(str(destination / target) for target in targets)),
                env=environment, capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            search = tomllib.loads((destination / ".config/dsearch/config.toml").read_text())
            self.assertFalse(search["http_enabled"])
            self.assertEqual(search["text_extensions"], [])
            self.assertTrue(search["index_paths"][0]["exclude_hidden"])
            self.assertEqual(search["index_paths"][0]["path"], str(Path.home()))
            niri_root = destination / ".config/niri"
            coordinator = niri_root / "config.kdl"
            for include in re.findall(r'^include "([^"]+)"$', coordinator.read_text(), re.M):
                self.assertTrue((niri_root / include).is_file(), include)
            for owner in ("dms", "custom"):
                self.assertFalse((niri_root / owner).exists())
            if shutil.which("niri"):
                def validate():
                    result = subprocess.run(("niri", "validate", "--config", str(coordinator)),
                                            capture_output=True, text=True, check=False)
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

                validate()
                (niri_root / "dms").mkdir()
                (niri_root / "dms/layout.kdl").write_text('layout { gaps 8; }\n')
                (niri_root / "custom").mkdir()
                (niri_root / "custom/binds.kdl").write_text('binds { Mod+B { spawn "firefox"; }; }\n')
                validate()
            environment_file = (destination / ".config/environment.d/60-nlzos.conf").read_text()
            self.assertIn("XDG_MENU_PREFIX=plasma-\n", environment_file)
            self.assertIn("QT_QPA_PLATFORMTHEME=qtengine", environment_file.splitlines())
            self.assertIn("QT_QPA_PLATFORMTHEME_QT6=qtengine", environment_file.splitlines())
            self.assertNotIn("XDG_MENU_PREFIX", (destination / ".config/niri/config.kdl").read_text())
            kitty = (destination / ".config/kitty/kitty.conf").read_text()
            self.assertIn("shell zsh", kitty)
            self.assertIn("globinclude dank-theme.conf", kitty)
            self.assertTrue((destination / ".zshrc").is_file())
            plugin_list = destination / ".config/sheldon/plugins.toml"
            plugins = tomllib.loads(plugin_list.read_text())["plugins"]
            self.assertEqual(list(plugins), ["autosuggestions", "syntax-highlighting"])
            for plugin in plugins.values():
                self.assertRegex(plugin["rev"], r"^[0-9a-f]{40}$")
            self.assertTrue(os.access(destination / ".local/bin/nlzos-zsh-setup", os.X_OK))
            tomllib.loads((destination / ".config/starship.toml").read_text())
            if shutil.which("zsh"):
                shell_env = dict(environment, HOME=str(destination), ZDOTDIR=str(destination),
                                 XDG_CONFIG_HOME=str(destination / ".config"))
                shell = subprocess.run(("zsh", "-fic", 'source "$HOME/.zshrc"; (( $+functions[compdef] ))'),
                                       env=shell_env, capture_output=True, text=True, timeout=15)
                self.assertEqual(shell.returncode, 0, shell.stdout + shell.stderr)
                self.assertEqual(shell.stderr, "")
            self.assertFalse((destination / "README.md").exists())
            if shutil.which("fastfetch"):
                config = destination / ".config/fastfetch/config.jsonc"
                fetch = subprocess.run(
                    ("fastfetch", "--config", str(config), "--pipe", "false", "--show-errors"),
                    env=dict(environment, HOME=str(destination), XDG_CONFIG_HOME=str(destination / ".config")),
                    capture_output=True, text=True, timeout=15,
                )
                self.assertEqual(fetch.returncode, 0, fetch.stdout + fetch.stderr)
                self.assertIn(r"\____//____/", re.sub(r"\x1b\[[0-9;]*m", "", fetch.stdout))
                for slot in (35, 36, 96):
                    self.assertIn(f"\x1b[{slot}m", fetch.stdout)


if __name__ == "__main__":
    unittest.main()
