"""Isolated tests of baseline decisions, including optional Secure Boot."""

from dataclasses import replace
from types import SimpleNamespace
import unittest

from install.baseline import BaselineEvidence, evaluate_baseline, snapshot_integration


class BaselineTests(unittest.TestCase):
    def test_snapshot_integration_preserves_failed_and_unknown_evidence(self):
        evidence = SimpleNamespace(**{name: True for name in (
            "snapshot_layout", "root_is_default", "snapper_root", "snapper_active",
            "current_entry_matches", "zypp_plugin_installed", "sdboot_plugin_installed",
        )})
        self.assertIs(snapshot_integration(evidence), True)
        evidence.snapper_root = None
        self.assertIsNone(snapshot_integration(evidence))
        evidence.zypp_plugin_installed = False
        self.assertIs(snapshot_integration(evidence), False)

    def setUp(self):
        self.evidence = BaselineEvidence(
            architecture="x86_64", uefi=True, active_bootloader="systemd-boot",
            root_btrfs=True, native_snapshot_integration=True,
            storage_unencrypted=True, secure_boot=False,
        )

    def test_secure_boot_is_optional(self):
        for value in (True, False, None):
            with self.subTest(secure_boot=value):
                self.assertEqual(evaluate_baseline(replace(self.evidence, secure_boot=value)), [])

    def test_required_mismatch_and_unknown_are_reported(self):
        cases = (
            ("architecture", "aarch64", "architecture"),
            ("uefi", False, "UEFI boot"),
            ("active_bootloader", "grub", "active bootloader"),
            ("root_btrfs", False, "Btrfs root"),
            ("native_snapshot_integration", None, "native snapshot integration"),
            ("storage_unencrypted", False, "unencrypted system, home and persistent swap"),
        )
        for field, value, feature in cases:
            with self.subTest(field=field):
                issues = evaluate_baseline(replace(self.evidence, **{field: value}))
                self.assertEqual(len(issues), 1)
                self.assertEqual(issues[0].feature, feature)
                self.assertEqual(issues[0].actual, value)


if __name__ == "__main__":
    unittest.main()
