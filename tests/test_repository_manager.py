"""Approved repository URLs use Zypper's native GPG and key prompt."""

from types import SimpleNamespace
import unittest

from install.repository_manager import RepositoryError, reconcile_repositories


SOURCE = SimpleNamespace(name="dux-dms", base_url="https://example.invalid/dux-dms")


def repo_table(*, enabled="Yes", gpg="(r ) Yes", uri=SOURCE.base_url, include_dux=True):
    rows = "1 | download.opensuse.org-oss | OSS | Yes | (r ) Yes | Yes | https://download.opensuse.org/tumbleweed/repo/oss/\n"
    if include_dux:
        rows += f"2 | dux-dms | Dux | {enabled} | {gpg} | Yes | {uri}\n"
    return (
        "# | Alias | Name | Enabled | GPG Check | Refresh | URI\n"
        "--+-------+------+---------+-----------+---------+----\n"
        + rows
    )


class RepositoryManagerTests(unittest.TestCase):
    def test_priority_repository_add_and_conflict(self):
        source = SimpleNamespace(name="nlzOS-packages", base_url="https://example.invalid/custom", priority=120)
        header = "# | Alias | Name | Enabled | GPG Check | Refresh | Priority | URI\n"
        official = "1 | oss | OSS | Yes | Yes | Yes | 99 | https://example.invalid/oss\n"
        for existing_priority in (None, 99, 120):
            with self.subTest(existing_priority=existing_priority):
                calls = []

                def run(command, **kwargs):
                    calls.append(command)
                    if "repos" not in command:
                        return SimpleNamespace(returncode=0)
                    self.assertIn("--priority", command)
                    priority = 120 if any("addrepo" in c for c in calls) else existing_priority
                    row = (f"2 | {source.name} | Custom | Yes | Yes | Yes | {priority} | {source.base_url}/\n"
                           if priority is not None else "")
                    return SimpleNamespace(returncode=0, stdout=header + official + row)

                result = reconcile_repositories((source,), terminal=True, run=run, zypper="zypper", sudo="sudo")
                self.assertEqual(result[0].state, "blocked" if existing_priority == 99 else "ready")
                self.assertEqual(any("refresh" in c for c in calls), existing_priority != 99)
                adds = [c for c in calls if "addrepo" in c]
                self.assertEqual(len(adds), int(existing_priority is None))
                if adds:
                    self.assertEqual(adds[0][-4:], ("--priority", "120", source.base_url, source.name))

    def test_existing_repository_must_be_enabled_and_gpg_checked(self):
        calls = []
        def run(command, **kwargs):
            calls.append(command)
            return SimpleNamespace(returncode=0, stdout=repo_table(), stderr="")
        result = reconcile_repositories((SOURCE,), terminal=True, run=run,
                                        zypper="zypper", sudo="sudo")
        self.assertEqual(result[0].state, "ready")
        self.assertEqual(sum("repos" in call and "--uri" in call for call in calls), 2)
        self.assertEqual(sum("refresh" in call for call in calls), 1)

        def unchecked(command, **kwargs):
            return SimpleNamespace(returncode=0, stdout=repo_table(gpg="(r ) No"), stderr="")
        blocked = reconcile_repositories((SOURCE,), terminal=True, run=unchecked,
                                         zypper="zypper", sudo="sudo")
        self.assertEqual(blocked[0].state, "blocked")
        self.assertIn("signature checks disabled", blocked[0].detail)

    def test_new_repository_enables_gpgcheck_and_native_prompt(self):
        calls = []
        def run(command, **kwargs):
            calls.append(command)
            if "repos" in command and "--uri" in command:
                listing_count = sum("repos" in item and "--uri" in item for item in calls)
                return SimpleNamespace(returncode=0,
                                       stdout=repo_table(include_dux=listing_count > 1), stderr="")
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        result = reconcile_repositories((SOURCE,), terminal=True, run=run,
                                        zypper="zypper", sudo="sudo")
        self.assertEqual(result[0].state, "ready")
        add = next(command for command in calls if "addrepo" in command)
        self.assertIn("--gpgcheck", add)
        self.assertNotIn("--gpgcheck-strict", add)
        self.assertNotIn("--no-gpgcheck", add)
        self.assertFalse(any("--gpgcheck-allow-unsigned" in command for command in calls))
        self.assertFalse(any("--gpg-auto-import-keys" in command for command in calls))

    def test_keyed_add_uses_temporary_repo_and_inspects_before_refresh(self):
        from pathlib import Path
        source = SimpleNamespace(name=SOURCE.name, base_url=SOURCE.base_url,
                                 key_url="https://example.invalid/key.asc")
        import tempfile
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        calls, paths = [], []
        def run(command, **kwargs):
            calls.append(command)
            if "addrepo" in command:
                path = Path(command[-1])
                paths.append(path)
                content = path.read_text()
                self.assertIn(f"baseurl={source.base_url}\n", content)
                self.assertIn(f"gpgkey={source.key_url}\n", content)
                self.assertIn("gpgcheck=1\n", content)
                (Path(directory.name) / "added.repo").write_text(content)
            if "repos" in command:
                count = sum("repos" in c for c in calls)
                return SimpleNamespace(returncode=0, stdout=repo_table(include_dux=count > 1))
            return SimpleNamespace(returncode=0, stdout="")
        result = reconcile_repositories((source,), terminal=True, run=run, zypper="zypper", sudo="sudo", repos_dir=directory.name)
        self.assertEqual(result[0].state, "ready")
        self.assertEqual([next((x for x in ("repos", "addrepo", "refresh") if x in c), None)
                          for c in calls], ["repos", "addrepo", "repos", "refresh", "repos"])
        self.assertFalse(paths[0].exists())

    def test_existing_key_definitions_fail_closed(self):
        import tempfile
        from pathlib import Path
        source = SimpleNamespace(name=SOURCE.name, base_url=SOURCE.base_url, key_url="https://example.invalid/key")
        valid = f"[{source.name}]\nbaseurl={source.base_url}\nenabled=1\ngpgcheck=1\ngpgkey={source.key_url}\n"
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory) / "one.repo"
            for content in (valid.replace(f"gpgkey={source.key_url}\n", ""),
                            valid.replace(source.key_url, "https://example.invalid/wrong"),
                            valid + f"gpgkey={source.key_url}\n"):
                repo.write_text(content)
                calls = []
                def run(command, **kwargs):
                    calls.append(command)
                    return SimpleNamespace(returncode=0, stdout=repo_table())
                result = reconcile_repositories((source,), terminal=True, run=run, zypper="zypper", sudo="sudo", repos_dir=directory)
                self.assertEqual(result[0].state, "blocked")
                self.assertIn("manually repair", result[0].detail)
                self.assertEqual(len(calls), 1)
            repo.write_text(valid)
            (Path(directory) / "two.repo").write_text(valid)
            result = reconcile_repositories((source,), terminal=True, run=run, zypper="zypper", sudo="sudo", repos_dir=directory)
            self.assertEqual(result[0].state, "blocked")
            self.assertIn("ambiguous", result[0].detail)

    def test_hidden_alias_and_malformed_definition_block_add(self):
        from pathlib import Path
        import tempfile
        from unittest.mock import Mock

        source = SimpleNamespace(name=SOURCE.name, base_url=SOURCE.base_url,
                                 key_url="https://example.invalid/key")
        valid = (f"[{source.name}]\nbaseurl={source.base_url}\nenabled=1\n"
                 f"gpgcheck=1\ngpgkey={source.key_url}\n")
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory) / "hidden.repo"
            for content, diagnostic in ((valid, "Alias exists outside Zypper listing"),
                                        ("broken definition\n", "Cannot safely inspect")):
                with self.subTest(diagnostic=diagnostic):
                    repo.write_text(content)
                    run = Mock(return_value=SimpleNamespace(returncode=0, stdout=repo_table(include_dux=False)))
                    result = reconcile_repositories((source,), terminal=True, run=run,
                                                    zypper="zypper", sudo="sudo", repos_dir=directory)
                    self.assertEqual(result[0].state, "blocked")
                    self.assertIn(diagnostic, result[0].detail)
                    self.assertEqual(run.call_count, 1)
                    self.assertIn("repos", run.call_args.args[0])

    def test_bad_post_add_state_never_refreshes(self):
        calls = []
        def run(command, **kwargs):
            calls.append(command)
            count = sum("repos" in c for c in calls)
            return SimpleNamespace(returncode=0, stdout=repo_table(include_dux=count > 1, gpg="No"))
        result = reconcile_repositories((SOURCE,), terminal=True, run=run, zypper="zypper", sudo="sudo")
        self.assertEqual(result[0].state, "failed")
        self.assertFalse(any("refresh" in c for c in calls))

    def test_invalid_urls_and_duplicate_definitions_rejected_before_commands(self):
        bad = [SimpleNamespace(name="other", base_url="http://example.invalid"),
               SimpleNamespace(name="other", base_url=SOURCE.base_url, key_url="http://example.invalid/key"),
               SimpleNamespace(name="other", base_url=SOURCE.base_url)]
        for source in bad:
            with self.subTest(source=source), self.assertRaises(RepositoryError):
                reconcile_repositories((SOURCE, source), terminal=True,
                                       run=lambda *_a, **_k: self.fail("unexpected command"),
                                       zypper="zypper", sudo="sudo")

    def test_duplicate_existing_uri_is_blocked(self):
        def run(command, **kwargs):
            return SimpleNamespace(returncode=0, stdout=repo_table() +
                                   f"3 | other | Other | Yes | Yes | Yes | {SOURCE.base_url}\n")
        result = reconcile_repositories((SOURCE,), terminal=True, run=run, zypper="zypper", sudo="sudo")
        self.assertEqual(result[0].state, "blocked")

    def test_repository_key_prompt_requires_interactive_terminal(self):
        with self.assertRaisesRegex(RepositoryError, "interactive terminal"):
            reconcile_repositories((SOURCE,), terminal=False, run=lambda *_a, **_k: None,
                                   zypper="zypper", sudo="sudo")


if __name__ == "__main__":
    unittest.main()