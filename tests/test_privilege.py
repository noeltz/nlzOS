"""Only owner-authorized, allowlisted read-only commands reach sudo."""

from types import SimpleNamespace
import unittest

from install.privilege import PrivilegeSession, privileged_command, with_privileged_fallback


class PrivilegeTests(unittest.TestCase):
    def test_allowlist_rejects_writes_and_argument_injection(self):
        self.assertEqual(privileged_command(("btrfs", "subvolume", "get-default", "/")),
                         ("/usr/sbin/btrfs", "subvolume", "get-default", "/"))
        self.assertIsNone(privileged_command(("btrfs", "subvolume", "delete", "/")))
        self.assertIsNone(privileged_command(("sdbootutil", "list-entries", "1; reboot")))
        self.assertIsNone(privileged_command(("blkid", "--output", "device", "--match-token", "UUID=x\n--help")))
        self.assertEqual(privileged_command(("sdbootutil", "list-entries", "12")),
                         ("/usr/bin/sdbootutil", "list-entries", "12"))

    def test_no_terminal_or_failed_authorization_never_invokes_privileged_reads(self):
        calls = []
        def fake(command, **kwargs):
            calls.append(command)
            return SimpleNamespace(returncode=1, stdout="")
        session = PrivilegeSession(terminal=False, run=fake)
        self.assertFalse(session.authorize())
        self.assertIsNone(session.read(("bootctl", "--no-pager", "status")))
        self.assertEqual(calls, [])
        session = PrivilegeSession(terminal=True, run=fake)
        self.assertFalse(session.authorize())
        self.assertIsNone(session.read(("bootctl", "--no-pager", "status")))
        self.assertEqual(calls, [("/usr/bin/sudo", "-v")])

    def test_only_failed_allowlisted_reads_are_retried(self):
        calls = []
        def fake(command, **kwargs):
            calls.append(command)
            return SimpleNamespace(returncode=0, stdout="evidence")
        session = PrivilegeSession(terminal=True, run=fake)
        self.assertTrue(session.authorize())
        successful = SimpleNamespace(returncode=0, stdout="normal")
        failed = SimpleNamespace(returncode=1, stdout="")
        runner = with_privileged_fallback(lambda command: successful if command[0] == "findmnt" else failed, session)
        self.assertEqual(runner(("findmnt", "--help")).stdout, "normal")
        self.assertEqual(runner(("btrfs", "subvolume", "get-default", "/")).stdout, "evidence")
        self.assertEqual(runner(("rm", "-rf", "/")).returncode, 1)
        self.assertEqual(calls[-1], ("/usr/bin/sudo", "--", "/usr/sbin/btrfs", "subvolume", "get-default", "/"))
        self.assertEqual(len(calls), 2)


if __name__ == "__main__":
    unittest.main()
