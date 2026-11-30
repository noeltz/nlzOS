"""Only declared files with satisfied prerequisites enter a bootstrap."""

from dataclasses import replace
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from install.components import ComponentError, load_component_manifest, select_component_targets
from install.package_manifest import inspect_manifest
from install.sources import load_sources


ROOT = Path(__file__).resolve().parents[1]


class ComponentTests(unittest.TestCase):
    def setUp(self):
        sources = load_sources(ROOT / "packages/sources.toml")
        packages = inspect_manifest(ROOT / "packages/manifest.toml", sources)
        names = {name for values in packages.profiles.values() for name in values}
        names.update(item.name for item in packages.packages)
        self.profiles = set(packages.profiles)
        self.names = names
        self.path = ROOT / "config/components.toml"

    def test_draft_cannot_be_applied_and_ready_requires_installed_packages(self):
        manifest = load_component_manifest(self.path, self.names, self.profiles)
        with self.assertRaises(ComponentError):
            select_component_targets(manifest, set(), lambda _: SimpleNamespace(state="installed"))
        ready = replace(manifest, status="ready")
        targets = select_component_targets(ready, set(), lambda _: SimpleNamespace(state="installed"))
        self.assertIn(Path(".config/niri/config.kdl"), targets)
        self.assertIn(Path(".zshrc"), targets)
        with self.assertRaises(ComponentError):
            select_component_targets(ready, set(), lambda _: SimpleNamespace(state="unknown"))
        with self.assertRaises(ComponentError):
            select_component_targets(ready, {"not-a-profile"}, lambda _: SimpleNamespace(state="installed"))

    def test_rejects_escape_duplicate_and_unknown_requirements(self):
        original = self.path.read_text()
        variants = (
            original.replace('target = "~/.zshrc"', 'target = "~/../escape"'),
            original.replace('target = "~/.zshrc"', 'target = "~/.config/niri/config.kdl"'),
            original.replace('requires = ["zsh", "starship"]', 'requires = ["unknown-package"]'),
            original.replace('profile = "base"', 'profile = ["base"]', 1),
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "components.toml"
            for text in variants:
                path.write_text(text)
                with self.subTest(text=text[-80:]), self.assertRaises(ComponentError):
                    load_component_manifest(path, self.names, self.profiles)


if __name__ == "__main__":
    unittest.main()
