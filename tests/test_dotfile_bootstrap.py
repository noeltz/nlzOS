"""Exercise first-run rendering and backup without touching the real home."""

from pathlib import Path
import shutil
import json
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from install.dotfile_backup import BackupError
from install.components import ComponentFile, ComponentManifest
from install.dotfile_bootstrap import apply_initial_components, prepare_component_backups, prepare_dotfile_backups, run_initial_bootstrap


DOTFILES = Path(__file__).resolve().parents[2] / "dotfiles"


@unittest.skipUnless(shutil.which("chezmoi") and shutil.which("git") and (DOTFILES / "dot_zshrc").is_file(),
                     "chezmoi, git or local dotfiles checkout unavailable")
class DotfileBootstrapTests(unittest.TestCase):
    def make_source(self, root):
        source = root / "source"
        source.mkdir()
        (source / "dot_zshrc").write_bytes((DOTFILES / "dot_zshrc").read_bytes())
        wrapper = source / "dot_local/bin/install-proton-pass-cli"
        wrapper.parent.mkdir(parents=True)
        wrapper.write_bytes((DOTFILES / "dot_local/bin/install-proton-pass-cli").read_bytes())
        def git(*args):
            return subprocess.run(("git", "-C", str(source), *args), capture_output=True,
                                  text=True, check=True).stdout.strip()
        git("init")
        git("add", "dot_zshrc", "dot_local/bin/install-proton-pass-cli")
        git("-c", "user.name=nlzOS test", "-c", "user.email=test@example.invalid", "commit", "-m", "test")
        return source, git("rev-parse", "HEAD")

    def test_renders_and_backs_up_before_touching_user_targets(self):
        with tempfile.TemporaryDirectory(prefix="nlzos-bootstrap-test-") as directory:
            root = Path(directory)
            home = root / "home"
            home.mkdir()
            source, revision = self.make_source(root)
            target = home / ".zshrc"
            target.write_text("existing user configuration\n")
            reports = []
            result = prepare_dotfile_backups(source, home, root / "backups" / "first",
                                             (Path(".zshrc"),), expected_revision=revision, report=reports.append)
            self.assertEqual(result[0].state, "backed-up")
            self.assertEqual(result[0].backup.read_text(), "existing user configuration\n")
            self.assertEqual(target.read_text(), "existing user configuration\n")
            self.assertEqual(len(reports), 1)
            repeated = prepare_dotfile_backups(source, home, root / "backups" / "first",
                                               (Path(".zshrc"),), expected_revision=revision, report=lambda _: None)
            self.assertEqual(repeated[0].state, "already-backed-up")

    def test_unmanaged_target_stops_before_backing_up(self):
        with tempfile.TemporaryDirectory(prefix="nlzos-bootstrap-test-") as directory:
            root = Path(directory)
            home = root / "home"
            home.mkdir()
            source, revision = self.make_source(root)
            (home / "unknown").write_text("local")
            with self.assertRaises(BackupError):
                prepare_dotfile_backups(source, home, root / "backups", (Path("unknown"),), expected_revision=revision)
            self.assertEqual((home / "unknown").read_text(), "local")
            self.assertFalse((root / "backups").exists())

    def test_changed_checkout_stops_before_backup(self):
        with tempfile.TemporaryDirectory(prefix="nlzos-bootstrap-test-") as directory:
            root = Path(directory)
            home = root / "home"
            home.mkdir()
            (home / ".zshrc").write_text("local")
            source, revision = self.make_source(root)
            (source / "dot_zshrc").write_text("uncommitted")
            with self.assertRaises(BackupError):
                prepare_dotfile_backups(source, home, root / "backups", (Path(".zshrc"),), expected_revision=revision)
            self.assertFalse((root / "backups").exists())

    def test_component_selection_precedes_render_and_backup(self):
        with tempfile.TemporaryDirectory(prefix="nlzos-bootstrap-test-") as directory:
            root = Path(directory)
            home = root / "home"
            home.mkdir()
            (home / ".zshrc").write_text("local")
            source, revision = self.make_source(root)
            component = ComponentFile("dot_zshrc", "~/.zshrc", "base", ("zsh",), "new-zsh")
            manifest = ComponentManifest("ready", (component,), frozenset({"base"}))
            query = lambda _: SimpleNamespace(state="installed")
            with self.assertRaises(BackupError):
                prepare_component_backups(manifest, set(), query, source, home, root / "custom-config",
                                          root / "backups", expected_revision=revision)
            with self.assertRaises(BackupError):
                prepare_component_backups(manifest, set(), lambda _: SimpleNamespace(state="unknown"),
                                          source, home, home / ".config", root / "backups", expected_revision=revision)
            self.assertFalse((root / "backups").exists())
            result = prepare_component_backups(manifest, set(), query, source, home, home / ".config",
                                               root / "backups", expected_revision=revision, report=lambda _: None)
            self.assertEqual(result[0].backup.read_text(), "local")
            self.assertEqual((home / ".zshrc").read_text(), "local")

    def test_initial_application_backs_up_and_is_repeatable(self):
        with tempfile.TemporaryDirectory(prefix="nlzos-bootstrap-test-") as directory:
            root = Path(directory)
            home = root / "home"
            home.mkdir()
            (home / ".zshrc").write_text("local before bootstrap\n")
            source, revision = self.make_source(root)
            component = ComponentFile("dot_zshrc", "~/.zshrc", "base", ("zsh",), "new-zsh")
            manifest = ComponentManifest("ready", (component,), frozenset({"base"}))
            query = lambda _: SimpleNamespace(state="installed")
            args = (manifest, set(), query, source, home, home / ".config", root / "backups" / "first")
            applied = apply_initial_components(*args, expected_revision=revision, report=lambda _: None)
            self.assertEqual(applied, (Path(".zshrc"),))
            self.assertEqual((home / ".zshrc").read_bytes(), (source / "dot_zshrc").read_bytes())
            self.assertEqual((root / "backups/first/.zshrc").read_text(), "local before bootstrap\n")
            apply_initial_components(*args, expected_revision=revision, report=lambda _: None)
            self.assertEqual((root / "backups/first/.zshrc").read_text(), "local before bootstrap\n")

    def test_initial_application_rejects_draft_before_changing_home(self):
        with tempfile.TemporaryDirectory(prefix="nlzos-bootstrap-test-") as directory:
            root = Path(directory)
            home = root / "home"
            home.mkdir()
            (home / ".zshrc").write_text("local")
            source, revision = self.make_source(root)
            component = ComponentFile("dot_zshrc", "~/.zshrc", "base", (), "new-zsh")
            manifest = ComponentManifest("draft", (component,), frozenset({"base"}))
            with self.assertRaises(BackupError):
                apply_initial_components(manifest, set(), lambda _: None, source, home, home / ".config",
                                         root / "backups", expected_revision=revision)
            self.assertEqual((home / ".zshrc").read_text(), "local")

    def test_locked_bootstrap_reuses_pending_id_and_marks_success(self):
        with tempfile.TemporaryDirectory(prefix="nlzos-bootstrap-test-") as directory:
            root = Path(directory)
            home = root / "home"
            home.mkdir()
            (home / ".zshrc").write_text("local")
            source, revision = self.make_source(root)
            component = ComponentFile("dot_zshrc", "~/.zshrc", "base", ("zsh",), "new-zsh")
            manifest = ComponentManifest("ready", (component,), frozenset({"base"}))
            state_dir = root / "state" / "nlz"
            with self.assertRaises(BackupError):
                run_initial_bootstrap(manifest, set(), lambda _: SimpleNamespace(state="unknown"), source,
                                      home, home / ".config", state_dir, "owner", expected_revision=revision)
            pending = json.loads((state_dir / "dotfile-bootstrap.json").read_text())
            self.assertEqual(pending["status"], "pending")
            result = run_initial_bootstrap(manifest, set(), lambda _: SimpleNamespace(state="installed"), source,
                                           home, home / ".config", state_dir, "owner", expected_revision=revision,
                                           report=lambda _: None)
            self.assertEqual(result, "complete")
            done = json.loads((state_dir / "dotfile-bootstrap.json").read_text())
            self.assertEqual(done["bootstrap_id"], pending["bootstrap_id"])
            self.assertEqual(done["status"], "complete")
            self.assertEqual((state_dir / "backups" / done["bootstrap_id"] / ".zshrc").read_text(), "local")
            (home / ".zshrc").write_text("user edit after first run")
            self.assertEqual(run_initial_bootstrap(manifest, set(), lambda _: None, source, home, home / ".config",
                                                   state_dir, "owner", expected_revision="b" * 40), "already-complete")
            self.assertEqual((home / ".zshrc").read_text(), "user edit after first run")
            self.assertEqual(run_initial_bootstrap(manifest, set(), lambda _: SimpleNamespace(state="installed"),
                                                   source, home, home / ".config", state_dir, "owner",
                                                   expected_revision=revision, reapply=True, report=lambda _: None), "complete")
            reapplied = json.loads((state_dir / "dotfile-bootstrap.json").read_text())
            self.assertNotEqual(done["bootstrap_id"], reapplied["bootstrap_id"])
            self.assertEqual((state_dir / "backups" / reapplied["bootstrap_id"] / ".zshrc").read_text(),
                             "user edit after first run")

    def test_changed_revision_requires_reapply_and_uses_new_content(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            home = root / "home"
            home.mkdir()
            source, old_revision = self.make_source(root)
            manifest = ComponentManifest("ready", (ComponentFile("dot_zshrc", "~/.zshrc", "base", (), "new-zsh"),), frozenset({"base"}))
            state_dir = root / "state"
            args = (manifest, set(), lambda _: None, source, home, home / ".config", state_dir, "owner")
            run_initial_bootstrap(*args, expected_revision=old_revision, report=lambda _: None)
            old_state = (state_dir / "dotfile-bootstrap.json").read_bytes()
            (home / ".zshrc").write_text("user edit")
            (source / "dot_zshrc").write_text("new revision content\n")
            subprocess.run(("git", "-C", str(source), "add", "dot_zshrc"), check=True)
            subprocess.run(("git", "-C", str(source), "-c", "user.name=test", "-c", "user.email=test@example.invalid", "commit", "-qm", "new"), check=True)
            revision = subprocess.check_output(("git", "-C", str(source), "rev-parse", "HEAD"), text=True).strip()
            self.assertEqual(run_initial_bootstrap(*args, expected_revision=revision), "already-complete")
            self.assertEqual((home / ".zshrc").read_text(), "user edit")
            self.assertEqual((state_dir / "dotfile-bootstrap.json").read_bytes(), old_state)
            self.assertEqual(run_initial_bootstrap(*args, expected_revision=revision, reapply=True, report=lambda _: None), "complete")
            state = json.loads((state_dir / "dotfile-bootstrap.json").read_text())
            self.assertEqual(state["revision"], revision)
            self.assertEqual((home / ".zshrc").read_text(), "new revision content\n")
            self.assertEqual((state_dir / "backups" / state["bootstrap_id"] / ".zshrc").read_text(), "user edit")

    def test_partial_apply_failure_preserves_pending_and_original_backup(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            home = root / "home"
            home.mkdir()
            (home / ".zshrc").write_text("original")
            source, revision = self.make_source(root)
            manifest = ComponentManifest("ready", (ComponentFile("dot_zshrc", "~/.zshrc", "base", (), "new-zsh"),), frozenset({"base"}))
            state_dir = root / "state"
            args = (manifest, set(), lambda _: None, source, home, home / ".config", state_dir, "owner")
            real_run = subprocess.run

            def fail_apply(command, **kwargs):
                if command[0] == "chezmoi" and "apply" in command and str(home) in command:
                    (home / ".zshrc").write_text("partially applied")
                    return SimpleNamespace(returncode=1, stderr=b"injected failure")
                return real_run(command, **kwargs)

            with patch("install.dotfile_bootstrap.subprocess.run", side_effect=fail_apply):
                with self.assertRaisesRegex(BackupError, "application failed"):
                    run_initial_bootstrap(*args, expected_revision=revision, report=lambda _: None)
            state = json.loads((state_dir / "dotfile-bootstrap.json").read_text())
            backup = state_dir / "backups" / state["bootstrap_id"] / ".zshrc"
            self.assertEqual(state["status"], "pending")
            self.assertEqual(backup.read_text(), "original")
            with self.assertRaises(BackupError):
                run_initial_bootstrap(*args, expected_revision=revision, reapply=True, report=lambda _: None)
            self.assertEqual(backup.read_text(), "original")
            self.assertEqual(json.loads((state_dir / "dotfile-bootstrap.json").read_text()), state)

    def test_personal_tool_is_only_applied_after_explicit_selection(self):
        with tempfile.TemporaryDirectory(prefix="nlzos-personal-tool-test-") as directory:
            root = Path(directory)
            home = root / "home"
            home.mkdir()
            source, revision = self.make_source(root)
            base = ComponentFile("dot_zshrc", "~/.zshrc", "base", (), "new-zsh")
            personal = ComponentFile("dot_local/bin/install-proton-pass-cli",
                                     "~/.local/bin/install-proton-pass-cli", "base", (), "none", "personal")
            manifest = ComponentManifest("ready", (base, personal), frozenset({"base"}))
            state_dir = root / "state/nlz"
            query = lambda _: SimpleNamespace(state="installed")

            self.assertEqual(run_initial_bootstrap(manifest, set(), query, source, home,
                                                   home / ".config", state_dir, "owner",
                                                   expected_revision=revision, report=lambda _: None), "complete")
            wrapper_target = home / ".local/bin/install-proton-pass-cli"
            self.assertFalse(wrapper_target.exists())
            base_state = json.loads((state_dir / "dotfile-bootstrap.json").read_text())

            self.assertEqual(run_initial_bootstrap(manifest, set(), query, source, home,
                                                   home / ".config", state_dir, "owner",
                                                   expected_revision=revision,
                                                   include_personal_tools=True,
                                                   report=lambda _: None), "already-complete")
            self.assertFalse(wrapper_target.exists())
            self.assertEqual(run_initial_bootstrap(manifest, set(), query, source, home,
                                                   home / ".config", state_dir, "owner",
                                                   expected_revision=revision, include_personal_tools=True,
                                                   reapply=True, report=lambda _: None), "complete")
            personal_state = json.loads((state_dir / "dotfile-bootstrap.json").read_text())
            self.assertTrue(wrapper_target.is_file())
            self.assertEqual(wrapper_target.read_bytes(),
                             (source / "dot_local/bin/install-proton-pass-cli").read_bytes())
            self.assertNotEqual(base_state["selection"], personal_state["selection"])
            self.assertNotEqual(base_state["bootstrap_id"], personal_state["bootstrap_id"])

    def test_destination_dependent_template_stops_before_replacing_file(self):
        with tempfile.TemporaryDirectory(prefix="nlzos-bootstrap-test-") as directory:
            root = Path(directory)
            home = root / "home"
            home.mkdir()
            (home / ".zshrc").write_text("local")
            source, _ = self.make_source(root)
            (source / "dot_zshrc").unlink()
            (source / "dot_zshrc.tmpl").write_text('{{ .chezmoi.destDir }}\n')
            subprocess.run(("git", "-C", str(source), "add", "-A"), check=True, capture_output=True)
            subprocess.run(("git", "-C", str(source), "-c", "user.name=test", "-c", "user.email=test@example.invalid",
                            "commit", "-m", "template"), check=True, capture_output=True)
            revision = subprocess.check_output(("git", "-C", str(source), "rev-parse", "HEAD"), text=True).strip()
            component = ComponentFile("dot_zshrc.tmpl", "~/.zshrc", "base", (), "new-zsh")
            manifest = ComponentManifest("ready", (component,), frozenset({"base"}))
            with self.assertRaisesRegex(BackupError, "differs between staging and destination"):
                apply_initial_components(manifest, set(), lambda _: None, source, home, home / ".config",
                                         root / "backups", expected_revision=revision)
            self.assertEqual((home / ".zshrc").read_text(), "local")
            self.assertFalse((root / "backups").exists())


if __name__ == "__main__":
    unittest.main()
