"""Read-only preflight evidence: real-shaped, negative and ambiguous inputs."""

import json
import unittest

from install.evidence import CommandResult, collect_basic, parse_bootctl_status, parse_root_filesystem


BOOT = """System:
      Firmware: UEFI 2.50
   Secure Boot: disabled

Current Boot Loader:
        Product: systemd-boot 262.2

Available Boot Loaders on ESP:
         File: systemd-boot 262.2
"""


class EvidenceTests(unittest.TestCase):
    def test_only_active_bootloader_counts(self):
        self.assertEqual(parse_bootctl_status(BOOT), ("systemd-boot", False))
        no_current = BOOT.replace("Current Boot Loader:", "Installed Boot Loader:")
        self.assertEqual(parse_bootctl_status(no_current), (None, False))
        self.assertEqual(parse_bootctl_status(BOOT.replace("disabled", "enabled")), ("systemd-boot", True))
        self.assertEqual(parse_bootctl_status(BOOT.replace("Secure Boot: disabled", "Secure Boot: unknown")), ("systemd-boot", None))
        self.assertEqual(parse_bootctl_status(BOOT.replace("Product: systemd-boot 262.2", "Product: grub 2"))[0], "grub")

    def test_ambiguous_or_malformed_evidence_is_unknown(self):
        duplicate = BOOT.replace("Product: systemd-boot 262.2", "Product: systemd-boot 262.2\n        Product: grub 2")
        self.assertIsNone(parse_bootctl_status(duplicate)[0])
        self.assertIsNone(parse_root_filesystem("not json"))
        self.assertIsNone(parse_root_filesystem('{"filesystems": [{"target": "/home", "fstype": "btrfs"}]}'))
        self.assertIsNone(parse_root_filesystem('{"filesystems": [{"target": "/"}]}'))
        self.assertTrue(parse_root_filesystem('{"filesystems": [{"target": "/", "fstype": "btrfs"}]}'))
        self.assertFalse(parse_root_filesystem('{"filesystems": [{"target": "/", "fstype": "ext4"}]}'))

    def test_collector_handles_host_container_and_command_failure(self):
        mount = json.dumps({"filesystems": [{"target": "/", "fstype": "btrfs"}]})
        calls = []
        def run(command):
            calls.append(command)
            if command[0] == "systemd-detect-virt":
                return CommandResult(1, "")
            if command[0] == "bootctl":
                return CommandResult(0, BOOT)
            return CommandResult(0, mount)
        host = collect_basic(runner=run, architecture="x86_64", efi_directory=lambda: True)
        self.assertEqual((host.container, host.uefi, host.active_bootloader, host.secure_boot, host.root_btrfs),
                         (False, True, "systemd-boot", False, True))
        self.assertTrue(all(command[0] != "sudo" for command in calls))
        container = collect_basic(runner=lambda cmd: CommandResult(0, "") if cmd[0] == "systemd-detect-virt" else None,
                                  efi_directory=lambda: True)
        self.assertEqual((container.container, container.uefi, container.active_bootloader, container.root_btrfs),
                         (True, None, None, None))
        unknown = collect_basic(runner=lambda cmd: None, efi_directory=lambda: True)
        self.assertEqual((unknown.container, unknown.uefi, unknown.active_bootloader), (None, None, None))


if __name__ == "__main__":
    unittest.main()
