"""Incomplete storage discovery must remain unknown."""

from pathlib import Path
import json
import stat
import tempfile
import unittest
from types import SimpleNamespace

from install.evidence import CommandResult
from install.storage_discovery import (MountSource, collect_storage, mount_backing_device, parse_active_swap,
                                       parse_fstab_swap, parse_mount_source, parse_swap_unit_properties, parse_swap_units,
                                       resolve_swap_spec, single_btrfs_member)


HEADER = "Filename\tType\tSize\tUsed\tPriority\n"
FSID = "3ec4e99a-b328-4b71-b275-31858f57268b"


class StorageDiscoveryTests(unittest.TestCase):
    def test_active_swap_parsing_and_escaped_paths(self):
        self.assertEqual(parse_active_swap(HEADER), [])
        self.assertEqual(parse_active_swap(HEADER + r"/swap\040file file 4096 0 -2" + "\n"),
                         [("/swap file", "file")])
        self.assertEqual(parse_active_swap(HEADER + "/dev/sda3 partition 4 0 -2\n"),
                         [("/dev/sda3", "partition")])
        self.assertIsNone(parse_active_swap(""))
        self.assertIsNone(parse_active_swap(HEADER + "/dev/sda unknown 4 0 -2\n"))
        self.assertIsNone(parse_active_swap(HEADER + r"/bad\999file file 4 0 -2" + "\n"))
        self.assertEqual(parse_active_swap(HEADER + r"/swap\134file file 4 0 -2" + "\n"),
                         [("/swap\\file", "file")])
        self.assertIsNone(parse_active_swap(HEADER + r"/bad\file file 4 0 -2" + "\n"))

    def test_fstab_swap_does_not_assume_unparsed_entries_are_safe(self):
        records = {"filesystems": [{"source": "UUID=example", "fstype": "swap"}]}
        self.assertEqual(parse_fstab_swap(json.dumps(records)), ["UUID=example"])
        self.assertEqual(parse_fstab_swap('{"filesystems": []}'), [])
        self.assertIsNone(parse_fstab_swap('{"filesystems": [{"fstype": "swap"}]}'))
        self.assertEqual(parse_fstab_swap('{"filesystems": [{"source": "/dev/sda", "fstype": "ext4"}]}'), [])
        self.assertIsNone(parse_fstab_swap('{"filesystems": [{"source": "/dev/sda"}]}'))
        self.assertIsNone(parse_fstab_swap(""))

    def test_mount_resolution_requires_matching_single_btrfs_member(self):
        record = {"filesystems": [{"target": "/", "source": "/dev/sda2[/@/home]", "fstype": "btrfs", "uuid": FSID}]}
        mount = parse_mount_source(json.dumps(record), "/home")
        self.assertEqual(mount, MountSource("/", "/dev/sda2[/@/home]", "btrfs", FSID))
        self.assertIsNone(parse_mount_source(json.dumps(record), "relative"))
        record["filesystems"][0]["target"] = "/other"
        self.assertIsNone(parse_mount_source(json.dumps(record), "/home"))
        self.assertIsNone(parse_mount_source('{"filesystems": []}', "/"))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / FSID
            (root / "devices").mkdir(parents=True)
            info = root / "devinfo" / "1"
            info.mkdir(parents=True)
            (root / "devices" / "sda2").symlink_to("/example/block/sda2")
            for key, value in {"missing": "0", "in_fs_metadata": "1", "replace_target": "0"}.items():
                (info / key).write_text(value, encoding="ascii")
            self.assertEqual(mount_backing_device(mount, sysfs=Path(directory)), "/dev/sda2")
            self.assertIsNone(mount_backing_device(MountSource("/", "/dev/sdb2", "btrfs", FSID), sysfs=Path(directory)))
            self.assertIsNone(mount_backing_device(MountSource("/", "/dev/sda2", "btrfs", None), sysfs=Path(directory)))

    def test_swap_units_are_inventory_not_proof_of_unencrypted_storage(self):
        self.assertEqual(parse_swap_units(""), [])
        self.assertEqual(parse_swap_units("dev-sda3.swap generated -\nvar-swap.swap disabled enabled\n"),
                         ["dev-sda3.swap", "var-swap.swap"])
        self.assertIsNone(parse_swap_units("unexpected status output\n"))
        self.assertIsNone(parse_swap_units("a.swap enabled\na.swap disabled\n"))

    def test_swap_unit_sources_fail_closed(self):
        units = ["one.swap", "two.swap"]
        data = "Id=one.swap\nLoadState=loaded\nWhat=/swapfile\n\nId=two.swap\nLoadState=loaded\nWhat=UUID=abcd\n"
        self.assertEqual(parse_swap_unit_properties(data, units), {"one.swap": "/swapfile", "two.swap": "UUID=abcd"})
        self.assertIsNone(parse_swap_unit_properties(data.replace("LoadState=loaded", "LoadState=not-found", 1), units))
        self.assertIsNone(parse_swap_unit_properties(data.replace("What=/swapfile", "What="), units))
        self.assertIsNone(parse_swap_unit_properties(data, ["one.swap"]))
        self.assertEqual(parse_swap_unit_properties("", []), {})

    def test_storage_inventory_gathers_independent_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / FSID
            (root / "devices").mkdir(parents=True)
            info = root / "devinfo" / "1"
            info.mkdir(parents=True)
            (root / "devices" / "sda2").symlink_to("/example/block/sda2")
            for key, value in {"missing": "0", "in_fs_metadata": "1", "replace_target": "0"}.items():
                (info / key).write_text(value, encoding="ascii")
            swaps = Path(directory) / "swaps"
            swaps.write_text(HEADER + "/dev/sda3 partition 4 0 -2\n", encoding="ascii")
            seen = []
            def runner(command):
                seen.append(command)
                if command[0] == "systemctl":
                    if command[1] == "show":
                        return CommandResult(0, "Id=dev-sda3.swap\nLoadState=loaded\nWhat=/dev/sda3\n")
                    return CommandResult(0, "dev-sda3.swap generated -\n")
                if command[0] == "blkid":
                    return CommandResult(0, "/dev/sda3\n")
                if "--fstab" in command:
                    return CommandResult(0, json.dumps({"filesystems": [{"source": "UUID=swap", "fstype": "swap"}]}))
                target = command[command.index("--target") + 1]
                return CommandResult(0, json.dumps({"filesystems": [{"target": target, "source": "/dev/sda2[/@]", "fstype": "btrfs", "uuid": FSID}]}))
            found = collect_storage(runner, sysfs=Path(directory), swaps_path=swaps, inspect_systemd=True,
                                    stat_path=lambda _: SimpleNamespace(st_mode=stat.S_IFBLK))
            self.assertEqual((found.root_backing, found.home_backing), ("/dev/sda2", "/dev/sda2"))
            self.assertEqual(found.active_swap, [("/dev/sda3", "partition")])
            self.assertEqual(found.fstab_swap, ["UUID=swap"])
            self.assertEqual(found.swap_units, ["dev-sda3.swap"])
            self.assertEqual(found.swap_unit_sources, {"dev-sda3.swap": "/dev/sda3"})
            self.assertEqual(found.resolved_swap_devices, {"/dev/sda3": "/dev/sda3", "UUID=swap": "/dev/sda3"})
            self.assertTrue(all(command[0] != "sudo" for command in seen))
            hidden = collect_storage(lambda command: None, sysfs=Path(directory), swaps_path=Path(directory) / "absent")
            self.assertEqual((hidden.root_backing, hidden.home_backing, hidden.active_swap, hidden.fstab_swap, hidden.swap_units),
                             (None, None, None, None, None))

    def test_swap_resolution_handles_devices_files_and_ambiguous_tags(self):
        block = lambda _: SimpleNamespace(st_mode=stat.S_IFBLK)
        regular = lambda _: SimpleNamespace(st_mode=stat.S_IFREG)
        self.assertEqual(resolve_swap_spec("/dev/sda3", lambda _: None, stat_path=block), "/dev/sda3")
        self.assertEqual(resolve_swap_spec("UUID=abc", lambda _: CommandResult(0, "/dev/sda3\n"), stat_path=block), "/dev/sda3")
        self.assertIsNone(resolve_swap_spec("UUID=abc", lambda _: CommandResult(0, "/dev/sda3\n/dev/sdb3\n"), stat_path=block))
        self.assertIsNone(resolve_swap_spec("UUID=abc", lambda _: None, stat_path=block))
        self.assertIsNone(resolve_swap_spec("not-a-path", lambda _: None, stat_path=block))
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / FSID
            (root / "devices").mkdir(parents=True)
            info = root / "devinfo" / "1"
            info.mkdir(parents=True)
            (root / "devices" / "sda2").symlink_to("/example/block/sda2")
            for key, value in {"missing": "0", "in_fs_metadata": "1", "replace_target": "0"}.items():
                (info / key).write_text(value, encoding="ascii")
            mounted = json.dumps({"filesystems": [{"target": "/", "source": "/dev/sda2[/@]", "fstype": "btrfs", "uuid": FSID}]})
            runner = lambda _: CommandResult(0, mounted)
            self.assertEqual(resolve_swap_spec("/swapfile", runner, sysfs=Path(directory), stat_path=regular), "/dev/sda2")
            self.assertIsNone(resolve_swap_spec("/swapfile", lambda _: None, sysfs=Path(directory), stat_path=regular))

    def test_single_btrfs_member_requires_complete_kernel_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / FSID
            devices = root / "devices"
            info = root / "devinfo" / "1"
            devices.mkdir(parents=True)
            info.mkdir(parents=True)
            (devices / "sda2").symlink_to("/example/block/sda2")
            for name, value in {"missing": "0", "in_fs_metadata": "1", "replace_target": "0"}.items():
                (info / name).write_text(value, encoding="ascii")
            self.assertEqual(single_btrfs_member(FSID, sysfs=Path(directory)), "/dev/sda2")
            (info / "missing").write_text("1", encoding="ascii")
            self.assertIsNone(single_btrfs_member(FSID, sysfs=Path(directory)))
            (info / "missing").write_text("0", encoding="ascii")
            (info / "replace_target").write_text("1", encoding="ascii")
            self.assertIsNone(single_btrfs_member(FSID, sysfs=Path(directory)))
            (info / "replace_target").write_text("0", encoding="ascii")
            (devices / "sdb2").symlink_to("/example/block/sdb2")
            self.assertIsNone(single_btrfs_member(FSID, sysfs=Path(directory)))
            self.assertIsNone(single_btrfs_member("../invalid", sysfs=Path(directory)))


if __name__ == "__main__":
    unittest.main()
