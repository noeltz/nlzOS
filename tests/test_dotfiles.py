"""Validate the initial desktop source with installed native tools when available."""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
import unittest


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
            result = subprocess.run(
                ("chezmoi", "--source", str(DOTFILES), "--destination", str(destination),
                 "--config", str(config), "--cache", str(root / "cache"), "apply"),
                env=environment, capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            search = tomllib.loads((destination / ".config/dsearch/config.toml").read_text())
            self.assertFalse(search["http_enabled"])
            self.assertEqual(search["text_extensions"], [])
            self.assertTrue(search["index_paths"][0]["exclude_hidden"])
            self.assertEqual(search["index_paths"][0]["path"], str(Path.home()))
            self.assertTrue((destination / ".config/niri/config.kdl").is_file())
            kitty = (destination / ".config/kitty/kitty.conf").read_text()
            self.assertIn("shell zsh", kitty)
            self.assertIn("globinclude dank-theme.conf", kitty)
            self.assertTrue((destination / ".zshrc").is_file())
            self.assertFalse((destination / "README.md").exists())


if __name__ == "__main__":
    unittest.main()
