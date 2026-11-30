"""First-run backups preserve files, links and existing backup records."""

from pathlib import Path
import os
import stat
import tempfile
import unittest

from install.dotfile_backup import BackupError, backup_before_replace, backup_rendered_targets


class DotfileBackupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.home = root / "home"
        self.home.mkdir()
        self.backups = root / "state" / "bootstrap-1"

    def test_conflicting_file_backup_is_preserved_across_resume(self):
        target = self.home / ".config/example.conf"
        target.parent.mkdir()
        target.write_bytes(b"local settings")
        target.chmod(0o640)
        first = backup_before_replace(self.home, Path(".config/example.conf"), b"new settings", self.backups)
        self.assertEqual(first.state, "backed-up")
        self.assertEqual(first.backup.read_bytes(), b"local settings")
        self.assertEqual(stat.S_IMODE(first.backup.stat().st_mode), 0o640)
        self.assertEqual(backup_before_replace(self.home, Path(".config/example.conf"), b"new settings", self.backups).state, "already-backed-up")
        target.write_bytes(b"newer user change")
        with self.assertRaises(BackupError):
            backup_before_replace(self.home, Path(".config/example.conf"), b"new settings", self.backups)
        self.assertEqual(first.backup.read_bytes(), b"local settings")

    def test_symlink_is_preserved_as_a_link(self):
        (self.home / "settings").symlink_to("somewhere")
        result = backup_before_replace(self.home, Path("settings"), b"desired", self.backups)
        self.assertTrue(result.backup.is_symlink())
        self.assertEqual(os.readlink(result.backup), "somewhere")
        self.assertTrue((self.home / "settings").is_symlink())

    def test_missing_and_matching_files_need_no_backup(self):
        self.assertEqual(backup_before_replace(self.home, Path("missing"), b"x", self.backups).state, "missing")
        (self.home / "existing").write_bytes(b"x")
        self.assertEqual(backup_before_replace(self.home, Path("existing"), b"x", self.backups).state, "unchanged")
        self.assertFalse(self.backups.exists())

    def test_rejects_path_escape_and_existing_directory(self):
        with self.assertRaises(BackupError):
            backup_before_replace(self.home, Path("../outside"), b"x", self.backups)
        (self.home / "directory").mkdir()
        with self.assertRaises(BackupError):
            backup_before_replace(self.home, Path("directory"), b"x", self.backups)

    def test_batch_backs_up_before_any_target_is_replaced(self):
        stage = self.home.parent / "stage"
        stage.mkdir()
        for name in ("first", "second"):
            (self.home / name).write_text("local " + name)
            (stage / name).write_text("new " + name)
        reports = []
        result = backup_rendered_targets(self.home, stage, self.backups,
                                         (Path("first"), Path("second")), report=reports.append)
        self.assertEqual([item.state for item in result], ["backed-up", "backed-up"])
        self.assertEqual((self.home / "first").read_text(), "local first")
        self.assertEqual((self.backups / "second").read_text(), "local second")
        self.assertEqual(len(reports), 2)
        self.assertTrue(all(str(self.backups) in line for line in reports))

    def test_batch_rejects_missing_and_duplicate_targets_before_backups(self):
        stage = self.home.parent / "stage"
        stage.mkdir()
        (self.home / "first").write_text("local")
        (stage / "first").write_text("new")
        for targets in ((Path("first"), Path("missing")), (Path("first"), Path("first"))):
            with self.subTest(targets=targets), self.assertRaises(BackupError):
                backup_rendered_targets(self.home, stage, self.backups, targets)
        self.assertFalse(self.backups.exists())

    def test_batch_saves_original_mode_even_when_content_matches(self):
        stage = self.home.parent / "stage"
        stage.mkdir()
        (self.home / "example").write_text("same")
        (self.home / "example").chmod(0o600)
        (stage / "example").write_text("same")
        (stage / "example").chmod(0o644)
        result = backup_rendered_targets(self.home, stage, self.backups, (Path("example"),), report=lambda _: None)
        self.assertEqual(result[0].state, "backed-up")
        self.assertEqual(stat.S_IMODE(result[0].backup.stat().st_mode), 0o600)


if __name__ == "__main__":
    unittest.main()
