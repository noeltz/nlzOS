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
        for unit in ("dms.service", "dsearch.service"):
            (self.units / unit).write_text("[Service]\nExecStart=/bin/true\n")

    def test_links_are_idempotent_and_search_needs_verification(self):
        plan = plan_session_links(self.config, self.units, search_filename_only=False)
        apply_session_links(plan)
        apply_session_links(plan)
        self.assertEqual((plan.wants_dir / "dms.service").readlink(), self.units / "dms.service")
        self.assertFalse((plan.wants_dir / "dsearch.service").exists())
        enabled = plan_session_links(self.config, self.units, search_filename_only=True)
        apply_session_links(enabled)
        self.assertEqual((enabled.wants_dir / "dsearch.service").readlink(), self.units / "dsearch.service")

    def test_conflict_is_not_overwritten_and_no_other_link_is_created(self):
        plan = plan_session_links(self.config, self.units, search_filename_only=True)
        plan.wants_dir.mkdir(parents=True)
        conflict = plan.wants_dir / "dsearch.service"
        conflict.write_text("user service")
        with self.assertRaises(SessionLinkError):
            apply_session_links(plan)
        self.assertEqual(conflict.read_text(), "user service")
        self.assertFalse((plan.wants_dir / "dms.service").exists())

    def test_missing_units_and_unknown_search_state_stop(self):
        (self.units / "dsearch.service").unlink()
        with self.assertRaises(SessionLinkError):
            plan_session_links(self.config, self.units, search_filename_only=True)
        with self.assertRaises(SessionLinkError):
            plan_session_links(self.config, self.units, search_filename_only=None)


if __name__ == "__main__":
    unittest.main()
