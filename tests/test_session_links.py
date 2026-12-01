"""Niri session bindings are prepared without starting user services."""

from pathlib import Path
import tempfile
import unittest

from install.session_links import SessionLinkError, apply_session_links, plan_session_links


class SessionLinksTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.config = root / "config"
        self.units = root / "units"
        self.units.mkdir()
        self.search = self.config / "systemd/user/dsearch.service"
        self.search.parent.mkdir(parents=True)
        for unit in (self.units / "dms.service", self.search):
            unit.write_text("[Service]\nExecStart=/bin/true\n")

    def test_links_are_idempotent_and_use_explicit_search_unit(self):
        plan = plan_session_links(self.config, self.units, self.search)
        apply_session_links(plan)
        apply_session_links(plan)
        self.assertEqual((plan.wants_dir / "dms.service").readlink(), self.units / "dms.service")
        self.assertEqual((plan.wants_dir / "dsearch.service").readlink(), self.search)

    def test_conflict_is_not_overwritten_and_no_other_link_is_created(self):
        plan = plan_session_links(self.config, self.units, self.search)
        plan.wants_dir.mkdir(parents=True)
        conflict = plan.wants_dir / "dsearch.service"
        conflict.write_text("user service")
        with self.assertRaises(SessionLinkError):
            apply_session_links(plan)
        self.assertEqual(conflict.read_text(), "user service")
        self.assertFalse((plan.wants_dir / "dms.service").exists())

    def test_missing_search_unit_does_not_fall_back_to_packaged_unit(self):
        (self.units / "dsearch.service").write_text(self.search.read_text())
        self.search.unlink()
        with self.assertRaisesRegex(SessionLinkError, "Project-managed Dux Search"):
            plan_session_links(self.config, self.units, self.search)


if __name__ == "__main__":
    unittest.main()
