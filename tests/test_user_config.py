"""User configuration remains blocked until its inputs are complete."""

from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from install.components import ComponentManifest
from install.dotfile_binding import DotfileBinding, DotfileBindingError, load_dotfile_binding
from install.user_config import UserConfigError, run_user_config


ROOT = Path(__file__).resolve().parents[1]


class UserConfigTests(unittest.TestCase):
    def test_ready_binding_and_malformed_revision(self):
        binding = load_dotfile_binding(ROOT / "config/dotfiles.toml")
        self.assertEqual(binding.status, "ready")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "binding.toml"
            path.write_text('schema_version = 1\nstatus = "ready"\nrepository = "https://github.com/noeltz/dotfiles.git"\nrevision = "abc"\n')
            with self.assertRaises(DotfileBindingError):
                load_dotfile_binding(path)

    def test_unverified_package_module_never_applies(self):
        kwargs = dict(user="owner", home=Path("/home/owner"), config_home=Path("/home/owner/.config"),
                      state_home=Path("/home/owner/.local/state"), source=Path("/home/owner/.local/share/chezmoi"),
                      binding=DotfileBinding("https://github.com/noeltz/dotfiles.git", "a" * 40, "ready"),
                      components=ComponentManifest("ready", (), frozenset({"base"})), profiles=set(),
                      query=lambda _: SimpleNamespace(state="installed"), packages_verified=False)
        with patch("install.user_config.run_initial_bootstrap") as bootstrap:
            with self.assertRaisesRegex(UserConfigError, "Package module prerequisites"):
                run_user_config(**kwargs)
            bootstrap.assert_not_called()
            kwargs["packages_verified"] = True
            bootstrap.return_value = "complete"
            self.assertEqual(run_user_config(**kwargs), "complete")
            self.assertEqual(bootstrap.call_args.kwargs["expected_revision"], "a" * 40)
            bootstrap.return_value = "already-complete"
            self.assertEqual(run_user_config(**kwargs), "already-complete")

    def test_personal_tool_opt_in_is_forwarded_to_bootstrap(self):
        kwargs = dict(user="owner", home=Path("/home/owner"), config_home=Path("/home/owner/.config"),
                      state_home=Path("/home/owner/.local/state"), source=Path("/home/owner/.local/share/chezmoi"),
                      binding=DotfileBinding("https://github.com/noeltz/dotfiles.git", "a" * 40, "ready"),
                      components=ComponentManifest("ready", (), frozenset({"base"})), profiles={"base"},
                      query=lambda _: SimpleNamespace(state="installed"), packages_verified=True,
                      include_personal_tools=True, reapply=True)
        with patch("install.user_config.run_initial_bootstrap", return_value="complete") as bootstrap:
            self.assertEqual(run_user_config(**kwargs), "complete")
        self.assertTrue(bootstrap.call_args.kwargs["include_personal_tools"])
        self.assertTrue(bootstrap.call_args.kwargs["reapply"])


if __name__ == "__main__":
    unittest.main()
