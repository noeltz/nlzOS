from types import SimpleNamespace
import unittest

from install.zypper_transaction import PackageRequest, TransactionError, _command, install_transaction


class ZypperTransactionTests(unittest.TestCase):
    def test_command_routes_official_and_external_requests_without_policy_flags(self):
        command = _command((PackageRequest("firefox", None), PackageRequest("brave", "brave-origin")),
                           zypper="zypper", sudo="sudo", official_repositories={"download.opensuse.org-oss", "download.opensuse.org-non-oss"})
        self.assertEqual(command, ("sudo", "--", "zypper", "--no-color", "--no-refresh", "install",
                                   "--from", "download.opensuse.org-non-oss",
                                   "--from", "download.opensuse.org-oss", "firefox", "brave-origin:brave"))
        self.assertFalse(any(flag in command for flag in ("--xmlout", "--non-interactive", "--dry-run",
                                                          "--no-allow-vendor-change", "--no-allow-name-change",
                                                          "--no-allow-arch-change", "--no-allow-downgrade")))

    def test_interactive_transaction_executes_native_command_and_verifies(self):
        calls = []
        def run(command, **kwargs):
            calls.append((command, kwargs))
            return SimpleNamespace(returncode=0)
        states = iter((False, True))
        result = install_transaction((PackageRequest("firefox", None),), {"oss"}, {"oss"},
                                     installed=lambda _name: next(states), terminal=True,
                                     run=run, zypper="zypper", sudo="sudo")
        self.assertEqual(result.exit_code, 0)
        self.assertEqual(result.verified, ("firefox",))
        self.assertEqual(calls[0][1], {"check": False})
        self.assertIn("--from", calls[0][0])

    def test_requires_terminal_and_valid_request(self):
        with self.assertRaises(TransactionError):
            install_transaction((PackageRequest("firefox", None),), {"oss"}, {"oss"},
                                installed=lambda _name: False, terminal=False, zypper="zypper", sudo="sudo",
                                run=lambda *_a, **_k: self.fail())
        with self.assertRaises(TransactionError):
            install_transaction((PackageRequest("bad", "unapproved"),), {"oss"}, {"oss"},
                                installed=lambda _name: False, terminal=True, zypper="zypper", sudo="sudo",
                                run=lambda *_a, **_k: self.fail())

    def test_declined_native_confirmation_is_not_success(self):
        states = iter((False, False))
        result = install_transaction((PackageRequest("firefox", None),), {"oss"}, {"oss"},
                                     installed=lambda _name: next(states), terminal=True,
                                     run=lambda *_a, **_k: SimpleNamespace(returncode=0),
                                     zypper="zypper", sudo="sudo")
        self.assertEqual(result.exit_code, 6)
        self.assertEqual(result.unresolved, ("firefox",))

    def test_unknown_post_transaction_state_is_not_called_cancellation(self):
        states = iter((False, None))
        result = install_transaction((PackageRequest("firefox", None),), {"oss"}, {"oss"},
                                     installed=lambda _name: next(states), terminal=True,
                                     run=lambda *_a, **_k: SimpleNamespace(returncode=0),
                                     zypper="zypper", sudo="sudo")
        self.assertEqual(result.exit_code, 5)

    def test_official_repositories_must_be_approved(self):
        with self.assertRaises(TransactionError):
            install_transaction((PackageRequest("firefox", None),), set(), {"oss"},
                                installed=lambda _name: False, terminal=True, zypper="zypper", sudo="sudo")


if __name__ == "__main__":
    unittest.main()
