"""Incomplete or contradictory package manifests must never produce a plan."""

from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from install.package_manifest import ManifestError, PackageManifest, inspect_manifest
from install.package_plan import PlanError, SourceCandidate, plan_official_rpms, reconcile_detailed_rpms, reconcile_package_set, select_package_source
from install.sources import load_sources


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "packages" / "manifest.toml"


class PackageManifestTests(unittest.TestCase):
    def setUp(self):
        self.sources = load_sources(ROOT / "packages" / "sources.toml")

    def test_draft_is_reviewable_but_not_installable(self):
        manifest = inspect_manifest(MANIFEST, self.sources)
        self.assertEqual(manifest.status, "draft")
        self.assertIn("MozillaFirefox", manifest.profiles["base"])
        self.assertGreater(len(manifest.unresolved), 0)
        with self.assertRaises(PlanError):
            plan_official_rpms(manifest, set(), lambda _: None)

    def test_conflicts_unapproved_sources_and_fallback_order_are_rejected(self):
        original = MANIFEST.read_text(encoding="utf-8")
        cases = (
            original.replace('"kitty", "lazygit"', '"kitty", "kitty", "lazygit"'),
            original.replace('source_order = ["dux-dms"]', 'source_order = ["dux-repo"]', 1),
            original.replace('source_order = ["tumbleweed", "dux-repo"]', 'source_order = ["dux-repo", "tumbleweed"]', 1),
            original.replace('condition = "greeter_requires_dux_qt_base"', 'condition = "always"'),
            original.replace('status = "draft"', 'status = "ready"'),
            original.replace('[profiles.gaming]', '[profiles.other]'),
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "manifest.toml"
            for data in cases:
                path.write_text(data, encoding="utf-8")
                with self.subTest(data=data[:70]), self.assertRaises(ManifestError):
                    inspect_manifest(path, self.sources)

    def test_planner_rechecks_unique_desired_packages_and_preserves_unknown(self):
        profiles = {"base": ("kitty", "git"), "development": ("git", "zed"),
                    "gaming": (), "virtualization": ()}
        manifest = PackageManifest("ready", (), profiles, ())
        calls = []
        def lookup(name):
            calls.append(name)
            return SimpleNamespace(state={"git": "installed", "kitty": "absent", "zed": "unknown"}[name])
        first = plan_official_rpms(manifest, {"development"}, lookup)
        second = plan_official_rpms(manifest, {"development"}, lookup)
        self.assertEqual(first, second)
        self.assertEqual(first.present_unverified, ("git",))
        self.assertEqual(first.missing, ("kitty",))
        self.assertEqual(first.unknown, ("zed",))
        self.assertEqual(calls, ["git", "kitty", "zed"] * 2)
        with self.assertRaises(PlanError):
            plan_official_rpms(manifest, {"unsupported"}, lookup)

    def test_source_fallback_requires_verified_absence_and_trust(self):
        manifest = inspect_manifest(MANIFEST, self.sources)
        package = next(item for item in manifest.packages if item.name == "quickshell")
        available = SourceCandidate("available", True, True)
        missing = SourceCandidate("not-found", True)
        error = SourceCandidate("error", True)
        untrusted = SourceCandidate("available", False)
        self.assertEqual(select_package_source(package, {"tumbleweed": available, "dux-repo": available}).source, "tumbleweed")
        self.assertEqual(select_package_source(package, {"tumbleweed": missing, "dux-repo": available}).source, "dux-repo")
        self.assertEqual(select_package_source(package, {"tumbleweed": error, "dux-repo": available}).state, "blocked")
        self.assertEqual(select_package_source(package, {"tumbleweed": missing, "dux-repo": untrusted}).state, "blocked")
        self.assertEqual(select_package_source(package, {"tumbleweed": missing}).state, "blocked")
        self.assertEqual(select_package_source(package, {"tumbleweed": SourceCandidate("available", True), "dux-repo": available}).state, "blocked")
        self.assertEqual(select_package_source(package, {"tumbleweed": SourceCandidate("available", True, False), "dux-repo": available}).source, "dux-repo")

    def test_conditional_package_requires_a_known_true_condition(self):
        manifest = inspect_manifest(MANIFEST, self.sources)
        package = next(item for item in manifest.packages if item.name == "dux-qt-base")
        sources = {"dux-repo": SourceCandidate("available", True, True)}
        self.assertEqual(select_package_source(package, sources).state, "blocked")
        self.assertEqual(select_package_source(package, sources, condition="false").state, "blocked")
        self.assertEqual(select_package_source(package, sources, condition=False).state, "not-required")
        self.assertEqual(select_package_source(package, sources, condition=True).source, "dux-repo")

    def test_detailed_package_resolution_is_not_silently_skipped(self):
        manifest = inspect_manifest(MANIFEST, self.sources)
        pretend_ready = PackageManifest("ready", (), manifest.profiles, manifest.packages)
        with self.assertRaisesRegex(PlanError, "resolution is not implemented"):
            plan_official_rpms(pretend_ready, set(), lambda _: None)
        artifact_only = PackageManifest("ready", (), manifest.profiles, (), manifest.artifacts)
        with self.assertRaisesRegex(PlanError, "resolution is not implemented"):
            plan_official_rpms(artifact_only, set(), lambda _: None)

    def test_detailed_reconciliation_preserves_optional_and_required_failures(self):
        draft = inspect_manifest(MANIFEST, self.sources)
        selected = tuple(p for p in draft.packages if p.name in ("dms", "niri", "brave-origin", "dux-qt-base"))
        ready = PackageManifest("ready", (), draft.profiles, selected)
        good = SourceCandidate("available", True, True)
        sources = {"dms": {"dux-dms": good}, "niri": {"tumbleweed": good}}
        calls = []
        def query(name):
            calls.append(name)
            return SimpleNamespace(state={"dms": "installed", "niri": "unknown"}[name])
        plan = reconcile_detailed_rpms(ready, set(), query, sources, {"greeter_requires_dux_qt_base": False})
        self.assertEqual(plan.present_unverified, (("dms", "dux-dms"),))
        self.assertEqual(plan.blocked[0][0], "niri")
        self.assertEqual(plan.deferred[0][0], "brave-origin")
        self.assertEqual(calls, ["dms", "niri"])
        with self.assertRaises(PlanError):
            reconcile_detailed_rpms(draft, set(), query, sources, {})

    def test_complete_inventory_view_keeps_artifacts_pending_and_profiles_distinct(self):
        draft = inspect_manifest(MANIFEST, self.sources)
        profiles = {"base": ("git",), "development": ("git", "zed"), "gaming": (), "virtualization": ()}
        dms = next(package for package in draft.packages if package.name == "dms")
        ready = PackageManifest("ready", (), profiles, (dms,), draft.artifacts)
        calls = []
        def query(name):
            calls.append(name)
            return SimpleNamespace(state={"git": "installed", "zed": "absent", "dms": "absent"}[name])
        result = reconcile_package_set(ready, {"development"}, query,
                                       {"dms": {"dux-dms": SourceCandidate("available", True, True)}}, {})
        self.assertEqual(result.official.present_unverified, ("git",))
        self.assertEqual(result.official.missing, ("zed",))
        self.assertEqual(result.detailed.install, (("dms", "dux-dms"),))
        self.assertEqual(result.pending_artifacts, ("pass-cli",))
        self.assertEqual(calls.count("git"), 1)
        with self.assertRaises(PlanError):
            reconcile_package_set(draft, set(), query, {}, {})


if __name__ == "__main__":
    unittest.main()
