"""Connectivity evidence remains separate from verified source trust."""

from types import SimpleNamespace
import unittest

from install.evidence import CommandResult
from install.network import collect_network


class NetworkTests(unittest.TestCase):
    def setUp(self):
        self.sources = (SimpleNamespace(name="dms", base_url="https://example.invalid/dms"),
                        SimpleNamespace(name="core", base_url="https://example.invalid/core"))

    def test_service_and_https_are_independent(self):
        calls = []
        def runner(command):
            calls.append(command)
            if command[0] == "systemctl":
                return CommandResult(0, "")
            return CommandResult(0 if "dms" in command[-1] else 22, "")
        found = collect_network(runner, self.sources, host_confirmed=True)
        self.assertTrue(found.networkmanager_active)
        self.assertEqual(found.source_reachability, {"dms": True, "core": False})
        self.assertTrue(all(command[0] != "sudo" for command in calls))
        self.assertTrue(all("--proto-redir" in command for command in calls if command[0] == "curl"))

    def test_container_and_failed_service_query_remain_unknown(self):
        def no_call(command):
            raise AssertionError("must not query the host from a container")
        hidden = collect_network(no_call, self.sources, host_confirmed=False)
        self.assertIsNone(hidden.networkmanager_active)
        self.assertEqual(hidden.source_reachability, {"dms": None, "core": None})
        failed = collect_network(lambda _: None, self.sources, host_confirmed=True)
        self.assertIsNone(failed.networkmanager_active)
        inactive = collect_network(lambda cmd: CommandResult(3, "") if cmd[0] == "systemctl" else None,
                                   self.sources, host_confirmed=True)
        self.assertFalse(inactive.networkmanager_active)

    def test_brave_metadata_uses_target_architecture(self):
        urls = []
        brave = SimpleNamespace(name="brave-origin", base_url="https://example.invalid/$basearch")
        def runner(command):
            if command[0] == "curl":
                urls.append(command[-1])
            return CommandResult(0, "")
        collect_network(runner, (brave,), host_confirmed=True)
        self.assertEqual(urls, ["https://example.invalid/x86_64/repodata/repomd.xml"])


if __name__ == "__main__":
    unittest.main()
