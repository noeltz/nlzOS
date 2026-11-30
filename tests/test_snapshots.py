"""Snapshot checks distinguish present, mismatched and unknown evidence."""

import json
import unittest

from install.evidence import CommandResult
from install.snapshots import (collect_snapshots, current_boot_entry, entry_in_snapshot_list,
                               root_is_default, snapper_active_snapshot, snapper_root_config,
                               snapshot_layout)


def mount(target, fsroot, uuid="fsid", fstype="btrfs"):
    return json.dumps({"filesystems": [{"target": target, "fstype": fstype, "fsroot": fsroot, "uuid": uuid}]})


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.root = mount("/", "/@/.snapshots/1/snapshot")
        self.snapshots = mount("/.snapshots", "/@/.snapshots")
        self.boot = "Current Boot Loader:\n        Product: systemd-boot 262\nKeyboard Layout: n/a\n  Current Entry: opensuse-kernel-1.conf\n\nAvailable Boot Loaders on ESP:\n"

    def test_layout_default_and_root_config(self):
        self.assertEqual(snapshot_layout(self.root, self.snapshots), (True, 1, "/@/.snapshots/1/snapshot"))
        self.assertFalse(snapshot_layout(self.root, mount("/.snapshots", "/@/.snapshots", "other"))[0])
        self.assertIsNone(snapshot_layout("{}", self.snapshots)[0])
        self.assertFalse(snapshot_layout(mount("/", "/@/ordinary"), self.snapshots)[0])
        self.assertTrue(root_is_default("ID 264 gen 315 top level 263 path @/.snapshots/1/snapshot", "/@/.snapshots/1/snapshot"))
        self.assertFalse(root_is_default("ID 264 gen 315 top level 263 path @/.snapshots/2/snapshot", "/@/.snapshots/1/snapshot"))
        self.assertIsNone(root_is_default("bad", "/@/.snapshots/1/snapshot"))
        self.assertTrue(snapper_root_config('{"configs": [{"config":"root", "subvolume":"/"}]}'))
        self.assertFalse(snapper_root_config('{"configs": [{"config":"root", "subvolume":"/home"}]}'))
        self.assertIsNone(snapper_root_config('{"configs": [{"config":"root"}, {"config":"root"}]}'))

    def test_snapshot_and_exact_boot_entry(self):
        records = '{"root": [{"number": 1, "active": true}]}'
        self.assertTrue(snapper_active_snapshot(records, 1))
        self.assertIsNone(snapper_active_snapshot(records, 2))
        self.assertEqual(current_boot_entry(self.boot), "opensuse-kernel-1.conf")
        self.assertIsNone(current_boot_entry(self.boot.replace("Current Boot Loader:", "Installed Boot Loader:")))
        self.assertTrue(entry_in_snapshot_list("opensuse-kernel-1.conf\n", "opensuse-kernel-1.conf"))
        self.assertFalse(entry_in_snapshot_list("opensuse-kernel-10.conf\n", "opensuse-kernel-1.conf"))
        self.assertIsNone(entry_in_snapshot_list("some unexpected output\n", "opensuse-kernel-1.conf"))

    def test_collector_withholds_container_and_failed_checks(self):
        calls = []
        def runner(command):
            calls.append(command)
            if command[0] == "findmnt":
                return CommandResult(0, self.root if command[3] == "/" else self.snapshots)
            if command[0] == "btrfs":
                return CommandResult(0, "ID 264 gen 315 top level 263 path @/.snapshots/1/snapshot")
            if command[0] == "snapper" and "list-configs" in command:
                return CommandResult(0, '{"configs": [{"config":"root", "subvolume":"/"}]}')
            if command[0] == "snapper":
                return CommandResult(0, '{"root": [{"number":1, "active":true}]}')
            if command[0] == "bootctl":
                return CommandResult(0, self.boot)
            if command[0] == "sdbootutil":
                return CommandResult(0, "opensuse-kernel-1.conf\n")
            return CommandResult(0, "")
        found = collect_snapshots(runner, host_confirmed=True)
        self.assertEqual(found.snapshot_id, 1)
        self.assertTrue(all((found.snapshot_layout, found.root_is_default, found.snapper_root,
                             found.snapper_active, found.current_entry_matches,
                             found.zypp_plugin_installed, found.sdboot_plugin_installed)))
        self.assertTrue(all(command[0] != "sudo" for command in calls))
        self.assertIsNone(collect_snapshots(lambda _: None, host_confirmed=True).snapshot_layout)
        calls.clear()
        self.assertIsNone(collect_snapshots(runner, host_confirmed=False).snapshot_id)
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
