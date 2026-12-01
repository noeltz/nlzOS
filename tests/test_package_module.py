"""Repository boundary checks for the native package transaction."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from install.package_module import run_package_module
from repository_manager import RepositoryRecord
from package_resolver import OFFICIAL_REPOSITORIES


class PackageModuleTests(unittest.TestCase):
    def setUp(self):
        self.records = tuple(RepositoryRecord(alias, alias, True, True, True, uri)
                             for alias, uri in OFFICIAL_REPOSITORIES.items())

    def run_module(self, listed, records, selected=()):
        with patch("install.package_module.selected_packages", return_value=listed):
            return run_package_module(None, (), set(), records, set(selected),
                                      lambda name: SimpleNamespace(state="absent"),
                                      terminal=True, run=lambda *a, **k: self.fail("must not run"),
                                      progress=lambda message: None)

    def test_missing_external_selection_is_rejected(self):
        result = self.run_module((("browser", "external"),), self.records)
        self.assertIn("external", result.messages[0])
        self.assertEqual(result.exit_code, 3)

    def test_spoofed_official_uri_is_rejected(self):
        bad = list(self.records)
        first = bad[0]
        bad[0] = RepositoryRecord(first.alias, first.name, True, True, True, "https://evil.invalid/")
        result = self.run_module((("browser", "tumbleweed"),), tuple(bad))
        self.assertEqual(result.exit_code, 3)
        self.assertIn(first.alias, result.messages[0])
        self.assertIn("missing or changed", result.messages[0])

    def test_external_repository_url_mismatch_is_surfaced(self):
        source = SimpleNamespace(name="external", base_url="https://approved.example/repo")
        record = RepositoryRecord("external", "external", True, True, True, "https://other.example/repo")
        with patch("install.package_module.selected_packages", return_value=(("browser", "external"),)):
            result = run_package_module(None, (source,), set(), self.records + (record,), {"external"},
                                        lambda name: self.fail("must not query inventory"),
                                        terminal=True, run=lambda *a, **k: self.fail("must not run"),
                                        progress=lambda message: None)
        self.assertEqual(result.exit_code, 3)
        self.assertIn("external", result.messages[0])
        self.assertIn("changed", result.messages[0])

    def test_unchecked_dependency_repository_is_rejected(self):
        bad = self.records + (RepositoryRecord("other", "other", True, False, True, "https://example.org/"),)
        result = self.run_module((("browser", "tumbleweed"),), bad)
        self.assertIn("other", result.messages[0])
        self.assertEqual(result.exit_code, 3)