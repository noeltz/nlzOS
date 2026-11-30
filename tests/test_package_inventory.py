"""The installed package inventory must distinguish absence from errors."""

import unittest

from install.evidence import CommandResult
from install.package_inventory import query_rpm


class RpmInventoryTests(unittest.TestCase):
    def test_installed_absent_and_multiple_versions(self):
        installed = query_rpm("example", lambda _: CommandResult(0, "example\t0:1.0-2\tx86_64\topenSUSE\nexample\t0:1.1-1\tx86_64\topenSUSE\n"))
        self.assertEqual(installed.state, "installed")
        self.assertEqual(len(installed.packages), 2)
        self.assertEqual(installed.packages[0].epoch_version_release, "0:1.0-2")
        self.assertEqual(query_rpm("example", lambda _: CommandResult(1, "package example is not installed\n")).state, "absent")

    def test_errors_or_unexpected_data_are_unknown(self):
        self.assertEqual(query_rpm("example", lambda _: None).state, "unknown")
        self.assertEqual(query_rpm("example", lambda _: CommandResult(1, "database is locked\n")).state, "unknown")
        self.assertEqual(query_rpm("example", lambda _: CommandResult(0, "other\t0:1-1\tx86_64\tvendor\n")).state, "unknown")
        self.assertEqual(query_rpm("example", lambda _: CommandResult(0, "")).state, "unknown")
        with self.assertRaises(ValueError):
            query_rpm("example;reboot", lambda _: None)


if __name__ == "__main__":
    unittest.main()
