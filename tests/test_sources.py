"""Repository entries are a small approved alias-to-URL map."""

from pathlib import Path
import tempfile
import unittest

from install.sources import SourceManifestError, load_sources


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "packages" / "sources.toml"


class SourceManifestTests(unittest.TestCase):
    def test_loads_approved_repository_urls(self):
        sources = {source.name: source for source in load_sources(MANIFEST)}
        self.assertEqual(set(sources), {"dux-dms", "dux-repo", "brave-origin", "nlzOS-packages"})
        self.assertEqual(sources["nlzOS-packages"].priority, 120)
        self.assertEqual(
            sources["brave-origin"].base_url,
            "https://brave-browser-rpm-release.s3.brave.com/$basearch",
        )
        self.assertEqual(sources["brave-origin"].key_url,
                         "https://brave-browser-rpm-release.s3.brave.com/brave-core.asc")
        self.assertIsNone(sources["dux-dms"].key_url)
        self.assertEqual(set(vars(sources["brave-origin"])),
                         {"name", "base_url", "key_url", "priority"})
        self.assertFalse(hasattr(sources["brave-origin"], "primary_packages"))

    def test_optional_key_url_validation(self):
        original = MANIFEST.read_text(encoding="utf-8")
        key = 'key_url = "https://brave-browser-rpm-release.s3.brave.com/brave-core.asc"'
        cases = ('"http://example.com/key"', '"https:///key"', '"https://user@example.com/key"',
                 '"https://example.com/key#fragment"', '"https://example.com/a b"', '""', '42',
                 '"https://example.com:0/key"', '"https://example.com:65536/key"',
                 '"https://example.com:abc/key"', r'"https://example.com/\u0001key"')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sources.toml"
            path.write_text(original.replace(key, ""), encoding="utf-8")
            self.assertIsNone(next(source for source in load_sources(path)
                                   if source.name == "brave-origin").key_url)
            for value in cases:
                path.write_text(original.replace(key, f"key_url = {value}"), encoding="utf-8")
                with self.subTest(value=value), self.assertRaises(SourceManifestError):
                    load_sources(path)
            path.write_text(original.replace(key, 'key_url = "https://example.com:8443/key"'),
                            encoding="utf-8")
            self.assertEqual(next(source for source in load_sources(path) if source.name == "brave-origin").key_url,
                             "https://example.com:8443/key")
            path.write_text(original.replace(key, 'unknown = "value"'), encoding="utf-8")
            with self.assertRaises(SourceManifestError):
                load_sources(path)

    def test_rejects_bad_schema_urls_and_duplicate_repositories(self):
        original = MANIFEST.read_text(encoding="utf-8")
        cases = (
            original.replace("schema_version = 1", "schema_version = true", 1),
            original.replace("https://download.opensuse.org/", "http://download.opensuse.org/", 1),
            original.replace("[sources.brave-origin]", "[sources.dux-dms]"),
            original.replace("project = \"Brave Origin Release Channel\"", "project = \"home:duxlabs-dev:dms\""),
            original.replace("base_url = \"https://brave-browser-rpm-release.s3.brave.com/$basearch\"",
                             "base_url = \"https://download.opensuse.org/repositories/home:/duxlabs-dev:/dms/openSUSE_Tumbleweed\""),
            original.replace("operator = \"Brave Software\"", "operator = \" \""),
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sources.toml"
            for text in cases:
                path.write_text(text, encoding="utf-8")
                with self.subTest(text=text[-100:]), self.assertRaises(SourceManifestError):
                    load_sources(path)


if __name__ == "__main__":
    unittest.main()