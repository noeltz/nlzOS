"""Approved repository URLs use Zypper's native GPG and key prompt."""

from types import SimpleNamespace
import unittest

from install.repository_manager import RepositoryError, reconcile_repositories


SOURCE = SimpleNamespace(name="dux-dms", base_url="https://example.invalid/dux-dms")


def repo_table(*, enabled="Yes", gpg="(r ) Yes", uri=SOURCE.base_url, include_dux=True):
    rows = "1 | download.opensuse.org-oss | OSS | Yes | (r ) Yes | Yes | https://download.opensuse.org/tumbleweed/repo/oss/\n"
    if include_dux:
        rows += f"2 | dux-dms | Dux | {enabled} | {gpg} | Yes | {uri}\n"
    return (
        "# | Alias | Name | Enabled | GPG Check | Refresh | URI\n"
        "--+-------+------+---------+-----------+---------+----\n"
        + rows
    )


class RepositoryManagerTests(unittest.TestCase):
    def test_existing_repository_must_be_enabled_and_gpg_checked(self):
        calls = []
        def run(command, **kwargs):
            calls.append(command)
            return SimpleNamespace(returncode=0, stdout=repo_table(), stderr="")
        result = reconcile_repositories((SOURCE,), terminal=True, run=run,
                                        zypper="zypper", sudo="sudo")
        self.assertEqual(result[0].state, "ready")
        self.assertEqual(sum("repos" in call and "--uri" in call for call in calls), 2)
        self.assertEqual(sum("refresh" in call for call in calls), 1)

        def unchecked(command, **kwargs):
            return SimpleNamespace(returncode=0, stdout=repo_table(gpg="(r ) No"), stderr="")
        blocked = reconcile_repositories((SOURCE,), terminal=True, run=unchecked,
                                         zypper="zypper", sudo="sudo")
        self.assertEqual(blocked[0].state, "blocked")
        self.assertIn("signature checks disabled", blocked[0].detail)

    def test_new_repository_enables_gpgcheck_and_native_prompt(self):
        calls = []
        def run(command, **kwargs):
            calls.append(command)
            if "repos" in command and "--uri" in command:
                listing_count = sum("repos" in item and "--uri" in item for item in calls)
                return SimpleNamespace(returncode=0,
                                       stdout=repo_table(include_dux=listing_count > 1), stderr="")
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        result = reconcile_repositories((SOURCE,), terminal=True, run=run,
                                        zypper="zypper", sudo="sudo")
        self.assertEqual(result[0].state, "ready")
        add = next(command for command in calls if "addrepo" in command)
        self.assertIn("--gpgcheck", add)
        self.assertNotIn("--gpgcheck-strict", add)
        self.assertNotIn("--no-gpgcheck", add)
        self.assertFalse(any("--gpgcheck-allow-unsigned" in command for command in calls))
        self.assertFalse(any("--gpg-auto-import-keys" in command for command in calls))

    def test_repository_key_prompt_requires_interactive_terminal(self):
        with self.assertRaisesRegex(RepositoryError, "interactive terminal"):
            reconcile_repositories((SOURCE,), terminal=False, run=lambda *_a, **_k: None,
                                   zypper="zypper", sudo="sudo")


if __name__ == "__main__":
    unittest.main()