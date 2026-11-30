"""The Zypper plan accepts dependencies only from selected/official repos."""

from types import SimpleNamespace
import unittest

from install.zypper_transaction import PackageRequest, preview_transaction


def xml(*solvables):
    rows = "".join(
        f'<solvable name="{name}" edition="1-1" arch="x86_64" repository="{repo}"/>'
        for name, repo in solvables
    )
    return f'<stream><install-summary><to-install>{rows}</to-install></install-summary></stream>'


class ZypperTransactionTests(unittest.TestCase):
    def test_dependency_from_listed_package_repository_is_allowed(self):
        result = preview_transaction(
            (PackageRequest("brave-origin", "brave-origin"),),
            {"download.opensuse.org-oss", "brave-origin", "dux-repo"},
            {"download.opensuse.org-oss"},
            dependency_repositories={"brave-origin"},
            repository_aliases={}, zypper="zypper", sudo="sudo",
            run=lambda *_args, **_kwargs: SimpleNamespace(
                returncode=0,
                stdout=xml(("brave-origin", "brave-origin"),
                           ("brave-keyring", "brave-origin"),
                           ("glibc", "download.opensuse.org-oss")),
                stderr=""),
        )
        self.assertEqual(result.blocked, ())
        self.assertEqual({rpm.name for rpm in result.install},
                         {"brave-origin", "brave-keyring", "glibc"})

    def test_dependency_from_unselected_third_party_repository_is_blocked(self):
        result = preview_transaction(
            (PackageRequest("brave-origin", "brave-origin"),),
            {"download.opensuse.org-oss", "brave-origin", "dux-repo"},
            {"download.opensuse.org-oss"},
            dependency_repositories={"brave-origin"},
            repository_aliases={}, zypper="zypper", sudo="sudo",
            run=lambda *_args, **_kwargs: SimpleNamespace(
                returncode=0,
                stdout=xml(("brave-origin", "brave-origin"),
                           ("unrelated-helper", "dux-repo")),
                stderr=""),
        )
        self.assertTrue(any("not used by the selected package lists" in item
                            for item in result.blocked))


if __name__ == "__main__":
    unittest.main()