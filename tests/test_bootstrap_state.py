"""First-run state retains its backup identity across interruptions."""

import os
from pathlib import Path
import stat
import tempfile
import unittest

from install.bootstrap_state import BootstrapStateError, locked_bootstrap


class BootstrapStateTests(unittest.TestCase):
    def test_invalid_resolved_revision_does_not_create_journal(self):
        with tempfile.TemporaryDirectory() as directory:
            state_dir = Path(directory)
            with self.assertRaisesRegex(BootstrapStateError, "Invalid resolved dotfile revision"):
                with locked_bootstrap(state_dir, "owner", lambda _: "main", set()):
                    self.fail("Invalid revision must not open the journal")
            self.assertFalse((state_dir / "dotfile-bootstrap.json").exists())

    def test_branch_resolution_skips_completed_runs_and_resumes_pending_revision(self):
        calls = []

        def resolve(pending):
            calls.append(pending)
            return pending or ("a" if len(calls) == 1 else "b") * 40

        with tempfile.TemporaryDirectory() as directory:
            args = (Path(directory) / "nlz", "owner", resolve, {"base"})
            with locked_bootstrap(*args) as state:
                original_id = state.bootstrap_id
            with locked_bootstrap(*args) as state:
                self.assertEqual(state.bootstrap_id, original_id)
                state.mark_complete()
            with locked_bootstrap(*args) as state:
                self.assertTrue(state.complete)
            self.assertEqual(calls, [None, "a" * 40])
            with locked_bootstrap(*args, reapply=True) as state:
                self.assertEqual(state.record["revision"], "b" * 40)
                self.assertNotEqual(state.bootstrap_id, original_id)
            self.assertEqual(calls[-1], None)

    def test_pending_retry_reuses_id_and_completed_state_is_not_reset(self):
        with tempfile.TemporaryDirectory() as directory:
            state_dir = Path(directory) / "nlz"
            revision = "a" * 40
            with locked_bootstrap(state_dir, "owner", lambda _: revision, {"base"}) as state:
                bootstrap_id = state.bootstrap_id
                self.assertFalse(state.complete)
                with self.assertRaises(BootstrapStateError):
                    with locked_bootstrap(state_dir, "owner", lambda _: revision, {"base"}):
                        pass
            with self.assertRaises(BootstrapStateError):
                with locked_bootstrap(state_dir, "owner", lambda _: "b" * 40, {"base"}):
                    pass
            with locked_bootstrap(state_dir, "owner", lambda _: revision, {"base"}) as state:
                self.assertEqual(state.bootstrap_id, bootstrap_id)
                state.mark_complete()
            with locked_bootstrap(state_dir, "owner", lambda _: "b" * 40, {"base", "gaming"}) as state:
                self.assertTrue(state.complete)
                self.assertEqual(state.bootstrap_id, bootstrap_id)
            with locked_bootstrap(state_dir, "owner", lambda _: "b" * 40, {"base"}, reapply=True) as state:
                new_id = state.bootstrap_id
                self.assertNotEqual(new_id, bootstrap_id)
                self.assertEqual(state.record["revision"], "b" * 40)
            with locked_bootstrap(state_dir, "owner", lambda _: "b" * 40, {"base"}, reapply=True) as state:
                self.assertEqual(state.bootstrap_id, new_id)
                self.assertFalse(state.complete)
                state.mark_complete()
            self.assertEqual(stat.S_IMODE((state_dir / "dotfile-bootstrap.json").stat().st_mode), 0o600)

    def test_invalid_or_symlink_state_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            state_dir = Path(directory) / "nlz"
            state_dir.mkdir()
            record = state_dir / "dotfile-bootstrap.json"
            record.write_text("not json")
            with self.assertRaises(BootstrapStateError):
                with locked_bootstrap(state_dir, "owner", lambda _: "a" * 40, set()):
                    pass
            record.unlink()
            record.symlink_to(Path(directory) / "other")
            with self.assertRaises(BootstrapStateError):
                with locked_bootstrap(state_dir, "owner", lambda _: "a" * 40, set()):
                    pass
            self.assertFalse(os.path.exists(Path(directory) / "other"))


if __name__ == "__main__":
    unittest.main()
