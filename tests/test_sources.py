"""Approved source bindings must not silently accept malformed assignments."""

from pathlib import Path
import tempfile
import unittest

from install.sources import SourceManifestError, load_sources


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "packages" / "sources.toml"


class SourceManifestTests(unittest.TestCase):
    def test_confirmed_bindings_and_assignments(self):
        sources = {source.name: source for source in load_sources(MANIFEST)}
        self.assertEqual(set(sources), {"dux-dms", "dux-repo", "brave-origin"})
        self.assertEqual(sources["dux-dms"].primary_packages, ("dms",))
        self.assertEqual(sources["dux-repo"].primary_packages, ("dux-greeter", "dux-search"))
        self.assertEqual(sources["dux-repo"].fingerprint, "0AB84258D6548122BBE6231F4691CFF5A73F311C")
        self.assertIn("niri", sources["dux-repo"].fallback_packages)
        self.assertEqual(sources["brave-origin"].primary_packages, ("brave-origin",))

    def test_invalid_sources_are_rejected(self):
        original = MANIFEST.read_text(encoding="utf-8")
        cases = (
            original.replace('schema_version = 1', 'schema_version = true'),
            original.replace('fingerprint = "0AB84258D6548122BBE6231F4691CFF5A73F311C"', 'fingerprint = "311C"', 1),
            original.replace('https://download.opensuse.org/', 'http://download.opensuse.org/', 1),
            original.replace('primary_packages = ["dms"]', 'primary_packages = ["dms", "dms"]'),
            original.replace('conditional_packages = []', 'conditional_packages = ["dms"]', 1),
            original.replace('fallback_packages = []', 'fallback_packages = []\nunknown = true', 1),
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sources.toml"
            for data in cases:
                path.write_text(data, encoding="utf-8")
                with self.subTest(data=data[:80]), self.assertRaises(SourceManifestError):
                    load_sources(path)


if __name__ == "__main__":
    unittest.main()
