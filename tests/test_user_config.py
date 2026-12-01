"""User configuration remains blocked until its inputs are complete."""

from pathlib import Path
import shutil
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from install.components import ComponentManifest
from install.dotfile_binding import DotfileBinding, DotfileBindingError, load_dotfile_binding
from install.user_config import UserConfigError, prepare_dotfiles_source, run_user_config


ROOT = Path(__file__).resolve().parents[1]


class UserConfigTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("git"), "Git unavailable")
    def test_main_advances_without_moving_sync_checkout(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            upstream, destination = root / "upstream", root / "chezmoi"

            def git(repo, *args):
                return subprocess.check_output(("git", "-C", str(repo), *args), text=True).strip()

            upstream.mkdir()
            git(upstream, "init", "-b", "main")
            git(upstream, "config", "user.name", "Test")
            git(upstream, "config", "user.email", "test@example.invalid")
            git(upstream, "commit", "--allow-empty", "-m", "initial")
            initial = git(upstream, "rev-parse", "HEAD")
            with prepare_dotfiles_source(str(upstream), "main", destination) as (checkout, revision):
                self.assertEqual(checkout, destination)
                self.assertEqual(revision, initial)
                self.assertEqual(git(checkout, "rev-parse", "--abbrev-ref", "@{upstream}"), "origin/main")
            git(upstream, "commit", "--allow-empty", "-m", "newer")
            latest = git(upstream, "rev-parse", "HEAD")
            (destination / "local-edit").write_text("leave untouched")
            with prepare_dotfiles_source(str(upstream), "main", destination) as (checkout, revision):
                self.assertNotEqual(checkout, destination)
                self.assertEqual(revision, latest)
                self.assertEqual(git(destination, "rev-parse", "HEAD"), initial)
                self.assertEqual((destination / "local-edit").read_text(), "leave untouched")
            self.assertFalse(checkout.exists())
            with prepare_dotfiles_source(str(upstream), "main", destination, initial) as (_, revision):
                self.assertEqual(revision, initial)

    def test_ready_binding_and_invalid_branch(self):
        binding = load_dotfile_binding(ROOT / "config/dotfiles.toml")
        self.assertEqual(binding.status, "ready")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "binding.toml"
            path.write_text('schema_version = 1\nstatus = "ready"\nrepository = "https://github.com/noeltz/dotfiles.git"\nbranch = "other"\n')
            with self.assertRaises(DotfileBindingError):
                load_dotfile_binding(path)

    def test_unverified_package_module_never_applies(self):
        kwargs = dict(user="owner", home=Path("/home/owner"), config_home=Path("/home/owner/.config"),
                      state_home=Path("/home/owner/.local/state"), source=lambda _: None,
                      binding=DotfileBinding("https://github.com/noeltz/dotfiles.git", "main", "ready"),
                      components=ComponentManifest("ready", (), frozenset({"base"})), profiles=set(),
                      query=lambda _: SimpleNamespace(state="installed"), packages_verified=False)
        with patch("install.user_config.run_initial_bootstrap") as bootstrap:
            with self.assertRaisesRegex(UserConfigError, "Package module prerequisites"):
                run_user_config(**kwargs)
            bootstrap.assert_not_called()
            kwargs["packages_verified"] = True
            bootstrap.return_value = "complete"
            self.assertEqual(run_user_config(**kwargs), "complete")
            bootstrap.return_value = "already-complete"
            self.assertEqual(run_user_config(**kwargs), "already-complete")

    def test_personal_tool_opt_in_is_forwarded_to_bootstrap(self):
        kwargs = dict(user="owner", home=Path("/home/owner"), config_home=Path("/home/owner/.config"),
                      state_home=Path("/home/owner/.local/state"), source=lambda _: None,
                      binding=DotfileBinding("https://github.com/noeltz/dotfiles.git", "main", "ready"),
                      components=ComponentManifest("ready", (), frozenset({"base"})), profiles={"base"},
                      query=lambda _: SimpleNamespace(state="installed"), packages_verified=True,
                      include_personal_tools=True, reapply=True)
        with patch("install.user_config.run_initial_bootstrap", return_value="complete") as bootstrap:
            self.assertEqual(run_user_config(**kwargs), "complete")
        self.assertTrue(bootstrap.call_args.kwargs["include_personal_tools"])
        self.assertTrue(bootstrap.call_args.kwargs["reapply"])


if __name__ == "__main__":
    unittest.main()
