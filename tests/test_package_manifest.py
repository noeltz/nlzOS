"""The package manifest is four plain lists grouped by approved repository."""

from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from install.package_manifest import ManifestError, inspect_manifest, selected_packages
from install.package_plan import PlanError, plan_packages
from install.sources import load_sources


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "packages/manifest.toml"
SOURCES = ROOT / "packages/sources.toml"


class PackageManifestTests(unittest.TestCase):
    def setUp(self):
        self.sources = load_sources(SOURCES)

    def test_base_contains_brave_and_third_party_packages_have_routes(self):
        manifest = inspect_manifest(MANIFEST, self.sources)
        requests = dict(selected_packages(manifest, set()))
        self.assertEqual(requests["MozillaFirefox"], "tumbleweed")
        self.assertEqual(requests["kitty-shell-integration"], "tumbleweed")
        self.assertEqual(requests["plasma6-workspace"], "tumbleweed")
        self.assertEqual(requests["dms"], "dux-dms")
        self.assertEqual(requests["dux-greeter"], "dux-repo")
        self.assertEqual(requests["brave-origin"], "brave-origin")
        self.assertNotIn("brave-keyring", requests)
        self.assertEqual(requests["qtengine"], "nlzOS-packages")
        self.assertEqual(requests["adw-gtk3-theme"], "nlzOS-packages")

    def test_profiles_add_only_their_listed_packages(self):
        manifest = inspect_manifest(MANIFEST, self.sources)
        base = set(dict(selected_packages(manifest, set())))
        self.assertEqual(set(dict(selected_packages(manifest, {"development"}))) - base,
                         {"docker", "zed"})
        self.assertEqual(set(dict(selected_packages(manifest, {"gaming"}))) - base,
                         {"steam"})
        self.assertEqual(set(dict(selected_packages(manifest, {"virtualization"}))) - base,
                         {"libvirt", "virt-manager"})

    def test_rejects_bad_source_alias_duplicate_or_invalid_profile(self):
        original = MANIFEST.read_text(encoding="utf-8")
        duplicate = original.replace('rpm = ["docker", "zed"]', 'rpm = ["docker", "docker"]')
        cases = (
            original.replace('brave-origin = ["brave-origin"]', 'unknown = ["brave-origin"]'),
            duplicate,
            original.replace('[profiles.gaming]', '[profiles.other]'),
            original.replace('rpm = ["steam"]', 'rpm = "steam"'),
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "manifest.toml"
            for text in cases:
                path.write_text(text, encoding="utf-8")
                with self.subTest(text=text[-100:]), self.assertRaises(ManifestError):
                    inspect_manifest(path, self.sources)

    def test_inventory_queries_each_selected_name_once_and_preserves_unknown(self):
        manifest = inspect_manifest(MANIFEST, self.sources)
        calls = []
        def query(name):
            calls.append(name)
            return SimpleNamespace(state="unknown" if name == "zed" else "absent")
        plan = plan_packages(manifest, {"development"}, query)
        self.assertEqual(len(calls), len(set(calls)))
        self.assertIn("brave-origin", plan.missing)
        self.assertIn("docker", plan.missing)
        self.assertIn("zed", plan.unknown)
        with self.assertRaises(PlanError):
            plan_packages(manifest, {"not-a-profile"}, query)

    def test_inventory_helper_rejects_unknown_profile_before_querying(self):
        manifest = inspect_manifest(MANIFEST, self.sources)
        calls = []
        with self.assertRaises(PlanError):
            plan_packages(manifest, {"not-a-profile"}, lambda name: calls.append(name))
        self.assertEqual(calls, [])

    def test_external_repository_scope_is_derived_from_listed_packages(self):
        from install.package_resolver import profile_repository_aliases
        manifest = inspect_manifest(MANIFEST, self.sources)
        listed = selected_packages(manifest, set())
        external = {"dux-dms", "dux-repo", "brave-origin", "nlzOS-packages"}
        official = ("download.opensuse.org-oss", "download.opensuse.org-non-oss",
                    "download.opensuse.org-tumbleweed")
        self.assertEqual(profile_repository_aliases(listed, official, external), external)


if __name__ == "__main__":
    unittest.main()