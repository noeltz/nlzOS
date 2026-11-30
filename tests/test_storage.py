"""Block ancestry must not mark encrypted or ambiguous storage as safe."""

import json
import unittest

from types import SimpleNamespace

from install.storage import classify_storage, unencrypted_ancestry


def lsblk(*nodes):
    return json.dumps({"blockdevices": list(nodes)})


def node(path, kind, fstype=None, children=None):
    result = {"path": path, "type": kind, "fstype": fstype}
    if children is not None:
        result["children"] = children
    return result


class StorageTests(unittest.TestCase):
    def test_direct_partitions_and_encrypted_chains(self):
        partition = node("/dev/nvme0n1p2", "part", "btrfs")
        disk = node("/dev/nvme0n1", "disk", children=[partition])
        self.assertTrue(unencrypted_ancestry(lsblk(disk), ["/dev/nvme0n1p2"]))
        crypt = node("/dev/mapper/root", "crypt", "btrfs")
        disk = node("/dev/sda", "disk", children=[node("/dev/sda2", "part", "crypto_LUKS", [crypt])])
        self.assertFalse(unencrypted_ancestry(lsblk(disk), ["/dev/mapper/root"]))

    def test_unknown_devices_and_topologies_are_not_approved(self):
        lvm = node("/dev/mapper/home", "lvm", "btrfs")
        disk = node("/dev/sda", "disk", children=[node("/dev/sda2", "part", children=[lvm])])
        self.assertIsNone(unencrypted_ancestry(lsblk(disk), ["/dev/mapper/home"]))
        self.assertIsNone(unencrypted_ancestry(lsblk(disk), ["/dev/missing"]))
        self.assertIsNone(unencrypted_ancestry(lsblk(disk), []))
        self.assertIsNone(unencrypted_ancestry(lsblk(node("/dev/sda2", "part", "btrfs")), ["/dev/sda2"]))
        self.assertIsNone(unencrypted_ancestry("invalid", ["/dev/sda"]))
        self.assertIsNone(unencrypted_ancestry(lsblk({"path": "/dev/sda"}), ["/dev/sda"]))

    def test_classification_requires_complete_swap_inventory(self):
        disk = node("/dev/sda", "disk", children=[node("/dev/sda1", "part", "btrfs"), node("/dev/sda2", "part", "swap")])
        runner = lambda _: SimpleNamespace(returncode=0, stdout=lsblk(disk))
        incomplete = SimpleNamespace(root_backing="/dev/sda1", home_backing="/dev/sda1", resolved_swap_devices=None)
        self.assertIsNone(classify_storage(incomplete, runner))
        complete = SimpleNamespace(root_backing="/dev/sda1", home_backing="/dev/sda1", resolved_swap_devices={"UUID=swap": "/dev/sda2"})
        self.assertTrue(classify_storage(complete, runner))
        self.assertIsNone(classify_storage(complete, lambda _: None))

    def test_all_selected_devices_and_all_parent_paths_matter(self):
        root = node("/dev/sda", "disk", children=[node("/dev/sda1", "part")])
        swap = node("/dev/sdb", "disk", children=[node("/dev/mapper/swap", "crypt")])
        self.assertFalse(unencrypted_ancestry(lsblk(root, swap), ["/dev/sda1", "/dev/mapper/swap"]))
        shared = node("/dev/mapper/shared", "part")
        encrypted_parent = node("/dev/sdc", "crypt", children=[shared])
        plain_parent = node("/dev/sdd", "disk", children=[shared])
        self.assertFalse(unencrypted_ancestry(lsblk(encrypted_parent, plain_parent), ["/dev/mapper/shared"]))


if __name__ == "__main__":
    unittest.main()
