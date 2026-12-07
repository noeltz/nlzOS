import importlib.util
from pathlib import Path
import subprocess
import unittest
from unittest.mock import Mock, call, patch


SPEC = importlib.util.spec_from_file_location(
    "installer_main", Path(__file__).resolve().parents[1] / "install" / "main.py"
)
main = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(main)

RPM_QUERY = ["/usr/bin/rpm", "-qa", "--queryformat", "%{NAME}\n"]
RPM_OPTIONS = {"capture_output": True, "text": True, "check": True}
REBOOT_CHECK = [main.ZYPPER, "--quiet", "needs-rebooting"]


def result(returncode=0, stdout="", stderr=""):
    return subprocess.CompletedProcess([], returncode, stdout, stderr)


class RepositoryUrlTests(unittest.TestCase):
    def test_native_brave_architectures(self):
        for arch in ("x86_64", "aarch64"):
            with self.subTest(arch=arch), patch.object(main.os, "uname", return_value=Mock(machine=arch)):
                self.assertEqual(main.repository_basearch(), arch)

    def test_unsupported_architecture_fails_closed(self):
        with patch.object(main.os, "uname", return_value=Mock(machine="armv7l")):
            with self.assertRaisesRegex(ValueError, "cannot safely resolve"):
                main.normalized_repository_url("https://example.com/$basearch")

    def test_variable_name_must_match_exactly(self):
        with patch.object(main, "repository_basearch") as architecture:
            for variable in ("$basearchitecture", "$basearch_extra", "${basearch_extra}"):
                url = "https://example.com/" + variable
                self.assertEqual(main.normalized_repository_url(url), url)
            architecture.assert_not_called()


class BraveRepositoryTests(unittest.TestCase):
    def setUp(self):
        _, repositories, profiles, defaults, _, _ = main.load_config(main.DEFAULT_CONFIG)
        self.repository = next(repo for repo in repositories if repo["alias"] == "brave-browser")
        self.profiles = profiles
        self.defaults = defaults
        self.console = Mock()
        self.summary = {}
        patcher = patch.object(main.subprocess, "run")
        self.run = patcher.start()
        self.addCleanup(patcher.stop)

    def test_bundled_configuration(self):
        self.assertEqual(self.repository, {
            "alias": "brave-browser",
            "url": "https://brave-browser-rpm-release.s3.brave.com/$basearch",
            "enabled": True,
            "autorefresh": True,
        })
        self.assertIn("desktop", self.defaults)
        self.assertEqual(self.profiles["desktop"]["packages"].count("brave-origin"), 1)
        self.assertIn("MozillaFirefox", self.profiles["desktop"]["packages"])

    def test_adds_and_refreshes_repository_with_gpg_check(self):
        self.run.side_effect = [result(stdout=b"<stream><repo-list/></stream>"), result(), result()]

        main.reconcile_repositories([self.repository], self.console, self.summary)

        self.assertEqual(self.run.call_args_list, [
            call([main.ZYPPER, "--xmlout", "--no-refresh", "repos", "--uri"],
                 stdout=subprocess.PIPE, check=True),
            call([main.ZYPPER, "addrepo", "--gpgcheck", "--enable", "--refresh", "--",
                  self.repository["url"], "brave-browser"], check=True),
            call([main.ZYPPER, "refresh", "--", "brave-browser"], check=True),
        ])

    def test_existing_repository_is_unchanged(self):
        self.run.return_value = result(stdout=(
            '<stream><repo-list><repo alias="brave-browser" enabled="1" autorefresh="1" '
            'gpgcheck="1" repo_gpgcheck="1"><url>' + self.repository["url"] +
            '</url></repo></repo-list></stream>'
        ))

        main.reconcile_repositories([self.repository], self.console, self.summary)

        self.assertEqual(self.run.call_count, 1)
        self.assertEqual(self.summary, {"Repositories": "Already correct"})

    def test_conflicting_repository_url_fails_before_mutation(self):
        self.run.return_value = result(stdout=(
            '<stream><repo-list><repo alias="brave-browser">'
            '<url>https://example.com/other</url></repo></repo-list></stream>'
        ))

        with self.assertRaisesRegex(ValueError, "no source was changed"):
            main.reconcile_repositories([self.repository], self.console, self.summary)

        self.assertEqual(self.run.call_count, 1)

    def test_expanded_repository_matches_target_architecture(self):
        for arch in ("x86_64", "aarch64"):
            for variable in ("$basearch", "${basearch}"):
                with self.subTest(arch=arch, variable=variable):
                    desired = dict(self.repository, url=self.repository["url"].replace("$basearch", variable))
                    self.run.reset_mock()
                    self.run.return_value = result(stdout=(
                        '<stream><repo-list><repo alias="brave-browser" enabled="1" autorefresh="1" '
                        'gpgcheck="1" repo_gpgcheck="1"><url>' +
                        desired["url"].replace(variable, arch) + '/</url></repo></repo-list></stream>'
                    ))
                    with patch.object(main, "repository_basearch", return_value=arch):
                        main.reconcile_repositories([desired], self.console, self.summary)
                    self.assertEqual(self.run.call_count, 1)
                    self.assertEqual(self.summary, {"Repositories": "Already correct"})

    def test_different_architecture_is_rejected(self):
        self.run.return_value = result(stdout=(
            '<stream><repo-list><repo alias="brave-browser"><url>' +
            self.repository["url"].replace("$basearch", "aarch64") +
            '</url></repo></repo-list></stream>'
        ))
        with patch.object(main, "repository_basearch", return_value="x86_64"):
            with self.assertRaisesRegex(ValueError, "no source was changed"):
                main.reconcile_repositories([self.repository], self.console, self.summary)
        self.assertEqual(self.run.call_count, 1)

    def test_basearch_is_not_a_wildcard(self):
        for url in (
            "https://example.com/x86_64",
            "https://brave-browser-rpm-release.s3.brave.com/other/x86_64",
            "https://brave-browser-rpm-release.s3.brave.com/x86_64-extra",
        ):
            with self.subTest(url=url):
                self.run.reset_mock()
                self.run.return_value = result(stdout=(
                    '<stream><repo-list><repo alias="brave-browser"><url>' + url +
                    '</url></repo></repo-list></stream>'
                ))
                with patch.object(main, "repository_basearch", return_value="x86_64"):
                    with self.assertRaisesRegex(ValueError, "no source was changed"):
                        main.reconcile_repositories([self.repository], self.console, self.summary)
                self.assertEqual(self.run.call_count, 1)

    def test_expanded_repository_still_requires_gpg_checking(self):
        self.run.return_value = result(stdout=(
            '<stream><repo-list><repo alias="brave-browser" gpgcheck="0"><url>' +
            self.repository["url"].replace("$basearch", "x86_64") +
            '</url></repo></repo-list></stream>'
        ))
        with patch.object(main, "repository_basearch", return_value="x86_64"):
            with self.assertRaisesRegex(ValueError, "GPG checking enabled"):
                main.reconcile_repositories([self.repository], self.console, self.summary)
        self.assertEqual(self.run.call_count, 1)


class InstallProfilesTests(unittest.TestCase):
    def setUp(self):
        self.console = Mock()
        self.summary = {}
        self.profiles = {
            "cli": {"packages": ["shell", "shared", "shell"]},
            "desktop": {"packages": ["shared", "window-manager"]},
        }
        patcher = patch.object(main.subprocess, "run")
        self.run = patcher.start()
        self.addCleanup(patcher.stop)

    def install(self, active):
        main.install_profiles(self.profiles, active, self.console, self.summary)

    def test_combined_desktop_transaction_deduplicates_and_installs_only_missing(self):
        self.run.side_effect = [result(stdout="shell\n"), result(),
                                result(stdout="shell\nshared\nwindow-manager\n"), result()]

        self.install(["cli", "desktop"])

        self.assertEqual(self.run.call_args_list, [
            call(RPM_QUERY, **RPM_OPTIONS),
            call([main.ZYPPER, "install", "--name", "--no-force-resolution",
                  "--no-recommends", "--", "shared", "window-manager"]),
            call(RPM_QUERY, **RPM_OPTIONS),
            call(REBOOT_CHECK),
        ])
        self.assertEqual(self.summary, {"Profile packages": "Installed: shared, window-manager"})

    def test_cli_transaction_keeps_recommends_enabled(self):
        self.run.side_effect = [result(stdout="other\n"), result(),
                                result(stdout="shell\nshared\n"), result()]

        self.install(["cli"])

        self.assertEqual(self.run.call_args_list, [
            call(RPM_QUERY, **RPM_OPTIONS),
            call([main.ZYPPER, "install", "--name", "--no-force-resolution",
                  "--", "shell", "shared"]),
            call(RPM_QUERY, **RPM_OPTIONS),
            call(REBOOT_CHECK),
        ])
        self.assertEqual(self.summary, {"Profile packages": "Installed: shell, shared"})

    def test_no_packages_skips_subprocesses(self):
        self.install([])
        self.run.assert_not_called()
        self.assertEqual(self.summary, {"Profile packages": "None requested"})

        self.profiles["desktop"]["packages"] = []
        self.install(["desktop"])
        self.run.assert_not_called()
        self.assertEqual(self.summary, {"Profile packages": "None requested"})

    def test_all_installed_skips_install_and_reboot_check(self):
        self.run.return_value = result(stdout="shell\nshared\nwindow-manager\n")
        self.install(["cli", "desktop"])
        self.run.assert_called_once_with(RPM_QUERY, **RPM_OPTIONS)
        self.assertEqual(self.summary, {"Profile packages": "Already installed"})

    def test_install_failure_stops_before_verification(self):
        self.run.side_effect = [result(stdout="other\n"), result(1)]
        with self.assertRaisesRegex(ValueError, "Zypper exited with status 1"):
            self.install(["cli"])
        self.assertEqual(self.run.call_count, 2)
        self.assertEqual(self.summary, {})

    def test_missing_packages_after_install_stops_before_reboot_check(self):
        self.run.side_effect = [result(stdout="other\n"), result(), result(stdout="shell\n")]
        with self.assertRaisesRegex(ValueError, "Requested packages are still missing: shared"):
            self.install(["cli"])
        self.assertEqual(self.run.call_count, 3)
        self.assertEqual(self.summary, {})

    def test_rpm_query_failures_prevent_install(self):
        for response, error in [
            (result(stdout=""), ValueError),
            (result(stdout="shell\n", stderr="rpm error"), ValueError),
            (subprocess.CalledProcessError(1, RPM_QUERY), subprocess.CalledProcessError),
        ]:
            with self.subTest(response=response):
                self.run.reset_mock(side_effect=True)
                self.run.side_effect = [response]
                with self.assertRaises(error):
                    self.install(["cli"])
                self.run.assert_called_once_with(RPM_QUERY, **RPM_OPTIONS)

    def test_reboot_recommended_by_either_command(self):
        for install_code, reboot_code in [(102, 0), (0, 102), (102, 102)]:
            with self.subTest(install_code=install_code, reboot_code=reboot_code):
                self.summary.clear()
                self.console.reset_mock()
                self.run.side_effect = [result(stdout="other\n"), result(install_code),
                                        result(stdout="shell\nshared\n"), result(reboot_code)]
                self.install(["cli"])
                self.assertEqual(self.summary["Reboot"], "Recommended; reboot manually when ready")
                self.console.print.assert_any_call("Zypper recommends a reboot. Reboot manually when ready.")

    def test_reboot_check_failure_reports_installed_packages(self):
        self.run.side_effect = [result(stdout="other\n"), result(),
                                result(stdout="shell\nshared\n"), result(1)]
        with self.assertRaisesRegex(ValueError, "Zypper could not check reboot status \\(exit 1\\)"):
            self.install(["cli"])
        self.assertEqual(self.run.call_args_list[-1], call(REBOOT_CHECK))
        self.assertEqual(self.summary, {"Profile packages": "Installed: shell, shared"})


if __name__ == "__main__":
    unittest.main()
