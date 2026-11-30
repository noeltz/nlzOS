"""Installer entry point for a reviewed openSUSE Tumbleweed desktop setup."""

import argparse
import os
from pathlib import Path
import pwd
import shutil
import subprocess
import sys

from config import ConfigError, load_config
from evidence import collect_basic, run_read_only
from storage_discovery import collect_storage
from storage import classify_storage
from snapshots import collect_snapshots
from sources import SourceManifestError, load_sources
from network import collect_network
from privilege import PrivilegeSession, with_privileged_fallback
from baseline import BaselineEvidence, evaluate_baseline, snapshot_integration
from package_inventory import query_rpm
from package_manifest import inspect_manifest, selected_packages
from package_plan import PlanError, plan_packages
from components import load_component_manifest
from dotfile_binding import load_dotfile_binding
from user_config import UserConfigError, run_user_config
from user_config import prepare_dotfiles_source
from package_module import run_package_module
from repository_manager import RepositoryError, parse_repository_table, reconcile_repositories
from session_links import SessionLinkError, apply_session_links, plan_session_links
from system_setup import SystemSetupError, prepare_greetd
from flatpak_apps import install_onlyoffice


MODULES = (
    "preflight", "base-update", "repositories", "platform", "packages",
    "system", "user-config", "session", "verify",
)


def _user_paths():
    home = Path(pwd.getpwuid(os.getuid()).pw_dir)
    config_home = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    state_home = Path(os.environ.get("XDG_STATE_HOME") or home / ".local/state")
    data_home = Path(os.environ.get("XDG_DATA_HOME") or home / ".local/share")
    return home, config_home, state_home, data_home


def _required_base_installed(manifest) -> tuple[bool, list[str]]:
    plan = plan_packages(manifest, set(), lambda name: query_rpm(name, run_read_only))
    missing = sorted((*plan.missing, *plan.unknown))
    return not missing, missing


def _selected_external_sources(manifest, profiles: set[str]) -> set[str]:
    """Return repository aliases named by the selected profile lists."""
    return {source for _name, source in selected_packages(manifest, profiles)
            if source != "tumbleweed"}


def _configure_user(project_root: Path, config, *, include_personal_tools: bool = False) -> str:
    sources = load_sources(project_root / "packages/sources.toml")
    packages = inspect_manifest(project_root / "packages/manifest.toml", sources)
    names = {name for name, _source in selected_packages(packages, set(packages.profiles))}
    components = load_component_manifest(project_root / "config/components.toml", names,
                                         set(packages.profiles))
    binding = load_dotfile_binding(project_root / "config/dotfiles.toml")
    home, config_home, state_home, data_home = _user_paths()
    source = prepare_dotfiles_source(binding.repository, binding.revision,
                                     data_home / "chezmoi", project_root)
    ready, missing = _required_base_installed(packages)
    if not ready:
        raise UserConfigError("Required base packages are not installed: " + ", ".join(missing))
    return run_user_config(
        user=config.user, home=home, config_home=config_home,
        state_home=state_home, source=source, binding=binding,
        components=components, profiles={"base"},
        query=lambda name: query_rpm(name, run_read_only), packages_verified=True,
        include_personal_tools=include_personal_tools,
    )


def _configure_session() -> str:
    if not shutil.which("niri-session"):
        raise SessionLinkError("The packaged niri-session command is missing.")
    result = subprocess.run(("rpm", "--query", "--list", "dms"),
                            capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise SessionLinkError("The DMS package is not installed.")
    units = [Path(line) for line in result.stdout.splitlines()
             if line.endswith("/systemd/user/dms.service")]
    if len(units) != 1 or not units[0].is_file():
        raise SessionLinkError("Could not find one packaged DMS user service unit.")
    home, config_home, _state_home, _data_home = _user_paths()
    if not shutil.which("dsearch"):
        raise SessionLinkError("The Dux Search package is installed without its dsearch command.")
    dsearch_unit = config_home / "systemd/user/dsearch.service"
    plan = plan_session_links(config_home, units[0].parent, dsearch_unit,
                              search_filename_only=True)
    apply_session_links(plan)
    return "Niri session is bound to packaged DMS and project-managed Dux Search services."


def _finish_desktop(project_root: Path, *, terminal: bool) -> int:
    try:
        print(f"Session: {_configure_session()}")
        print(f"System setup: {prepare_greetd(project_root, terminal=terminal)}")
    except (OSError, SessionLinkError, SystemSetupError) as exc:
        print(f"Desktop setup paused: {exc}", file=sys.stderr)
        return 7
    if not terminal:
        print("Graphical login is enabled for the next boot; start it later with: sudo systemctl start greetd")
        return 0
    if input("Start the graphical login now? [y/N] ").strip().casefold() in ("y", "yes"):
        sudo = shutil.which("sudo")
        systemctl = shutil.which("systemctl") or "systemctl"
        if not sudo or subprocess.run((sudo, "--", systemctl, "start", "greetd.service"), check=False).returncode != 0:
            print("greetd did not start; it remains enabled for the next boot.", file=sys.stderr)
            return 7
        print("Graphical login started on VT 1.")
    else:
        print("Graphical login is enabled for the next boot; start it later with: sudo systemctl start greetd")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Set up nlzOS on an existing openSUSE Tumbleweed installation.",
        allow_abbrev=False,
    )
    parser.add_argument("--config", type=Path, help="path to installer TOML configuration")
    parser.add_argument("--module", choices=MODULES, help="rerun one installer module")
    parser.epilog = "Package targets are declared in packages/manifest.toml; every listed profile package is requested."
    parser.add_argument("--include-personal-tools", action="store_true",
                        help="include opt-in personal dotfiles (only with --module user-config)")
    args = parser.parse_args(argv)
    if args.include_personal_tools and args.module != "user-config":
        print("--include-personal-tools is valid only with --module user-config.", file=sys.stderr)
        return 2
    try:
        config = load_config(args.config, real_uid=os.getuid())
    except ConfigError as exc:
        print(f"Invalid installer input: {exc}", file=sys.stderr)
        return 2

    if args.module == "user-config":
        try:
            print(f"User configuration: {_configure_user(Path(__file__).resolve().parent.parent, config, include_personal_tools=args.include_personal_tools)}")
        except (OSError, ValueError, KeyError, UserConfigError) as exc:
            print(f"User configuration unavailable: {exc}", file=sys.stderr)
            return 3
        return _finish_desktop(Path(__file__).resolve().parent.parent,
                               terminal=sys.stdin.isatty() and sys.stdout.isatty())

    if (args.module or "packages") == "packages":
        full_install = args.module is None
        project_root = Path(__file__).resolve().parent.parent
        if full_install:
            preflight_status = main(["--config", str(args.config), "--module", "preflight"]
                                    if args.config else ["--module", "preflight"])
            if preflight_status != 0:
                return preflight_status
        try:
            sources = load_sources(project_root / "packages" / "sources.toml")
            manifest = inspect_manifest(project_root / "packages" / "manifest.toml", sources)
        except (ValueError, SourceManifestError) as exc:
            print(f"Invalid package or source manifest: {exc}", file=sys.stderr)
            return 3
        zypper = shutil.which("zypper")
        sudo = shutil.which("sudo")
        if not zypper or not sudo:
            print("The packages module requires zypper and sudo from openSUSE.", file=sys.stderr)
            return 3
        terminal = sys.stdin.isatty() and sys.stdout.isatty()
        if not terminal:
            print("Run the packages module in a terminal so Zypper can show and confirm its plan.", file=sys.stderr)
            return 3
        listing = subprocess.run((zypper, "--no-color", "--no-refresh", "repos", "--uri"),
                                 capture_output=True, text=True, check=False)
        if listing.returncode != 0:
            print("Cannot inspect configured Zypper repositories.", file=sys.stderr)
            return 3
        try:
            records = parse_repository_table(listing.stdout)
            profiles = {"base"}
            required_sources = _selected_external_sources(manifest, profiles)
            selected_sources = tuple(source for source in sources if source.name in required_sources)
            # Repository URLs and package assignments are allowlisted. Zypper
            # enforces signed metadata and GPG checks, including its native key
            # prompt when a source is first added.
            outcomes = reconcile_repositories(
                selected_sources, terminal=True,
                zypper=zypper, sudo=sudo,
            )
            for outcome in outcomes:
                print(f"Repository {outcome.alias}: {outcome.state} — {outcome.detail}")
            ready = {item.alias for item in outcomes if item.state == "ready"}
            if ready != required_sources:
                return 3
            listing = subprocess.run((zypper, "--no-color", "--no-refresh", "repos", "--uri"),
                                     capture_output=True, text=True, check=False)
            if listing.returncode != 0:
                print("Cannot verify configured Zypper repositories.", file=sys.stderr)
                return 3
            records = parse_repository_table(listing.stdout)
        except (RepositoryError, OSError) as exc:
            print(f"Repository setup failed: {exc}", file=sys.stderr)
            return 3
        print("Resolving the reviewed Base RPM transaction; Zypper will show the package plan when ready…",
              flush=True)
        result = run_package_module(
            manifest, sources, profiles, records, ready,
            lambda name: query_rpm(name, run_read_only), terminal=True,
            run=subprocess.run, zypper=zypper, sudo=sudo,
        )
        for message in result.messages:
            print(message)
        if result.exit_code == 7:
            print("Base RPM installation finished with outstanding items shown above.")
        elif result.exit_code == 0:
            print("Base RPM package set is installed and verified.")
        if not full_install or result.exit_code not in (0, 7):
            return result.exit_code
        ready, missing = _required_base_installed(manifest)
        if not ready:
            print("Full setup paused; required RPMs are still missing: " + ", ".join(missing), file=sys.stderr)
            return 7
        onlyoffice_ok, onlyoffice_detail = install_onlyoffice()
        print(f"ONLYOFFICE: {onlyoffice_detail}")
        if not onlyoffice_ok:
            result = type(result)(7, result.messages, result.requests, result.installed,
                                  tuple((*result.unresolved, "onlyoffice")))
        try:
            print(f"User configuration: {_configure_user(project_root, config)}")
        except (OSError, ValueError, KeyError, UserConfigError) as exc:
            print(f"Desktop setup paused: {exc}", file=sys.stderr)
            return 7
        completion = _finish_desktop(project_root, terminal=True)
        if completion != 0:
            return completion
        return 7 if result.exit_code == 7 or not onlyoffice_ok else 0

    if args.module == "session":
        try:
            print(f"Session: {_configure_session()}")
        except (OSError, SessionLinkError) as exc:
            print(f"Session setup failed: {exc}", file=sys.stderr)
            return 3
        return 0

    if args.module == "system":
        return _finish_desktop(Path(__file__).resolve().parent.parent,
                               terminal=sys.stdin.isatty() and sys.stdout.isatty())

    if args.module == "preflight":
        try:
            sources = load_sources(Path(__file__).resolve().parent.parent / "packages" / "sources.toml")
        except SourceManifestError as exc:
            print(f"Invalid source manifest: {exc}", file=sys.stderr)
            return 3
        basic = collect_basic()
        runner = run_read_only
        authorization = None
        if basic.container is False:
            session = PrivilegeSession()
            if session.terminal:
                print("Some read-only preflight checks use sudo; authenticate in this terminal if prompted.", flush=True)
                authorization = session.authorize()
                if authorization:
                    runner = with_privileged_fallback(run_read_only, session)
                    basic = collect_basic(runner=runner)
            else:
                print("No interactive terminal: privileged preflight checks may remain unknown.", flush=True)
        def display(value: object) -> str:
            if value is None:
                return "unknown"
            if isinstance(value, bool):
                return "yes" if value else "no"
            return str(value)
        print("Preflight evidence:")
        print(f"  Architecture: {basic.architecture}")
        print(f"  Container: {display(basic.container)}")
        print(f"  sudo authorization: {display(authorization)}")
        print(f"  UEFI: {display(basic.uefi)}")
        print(f"  Active bootloader: {display(basic.active_bootloader)}")
        print(f"  Secure Boot (optional): {display(basic.secure_boot)}")
        print(f"  Root filesystem is Btrfs (current namespace): {display(basic.root_btrfs)}")
        storage = collect_storage(runner, inspect_systemd=basic.container is False)
        def count(items: list | None) -> str:
            return str(len(items)) if items is not None else "unknown"
        print(f"  Root backing device identified (current namespace): {display(storage.root_backing is not None)}")
        print(f"  Home backing device identified (current namespace): {display(storage.home_backing is not None)}")
        print(f"  Active swap entries reported by kernel: {count(storage.active_swap)}")
        print(f"  Configured fstab swap entries: {count(storage.fstab_swap)}")
        print(f"  Swap unit files: {count(storage.swap_units)}")
        print(f"  Swap unit sources identified: {count(storage.swap_unit_sources)}")
        print(f"  Swap sources resolved to backing devices: {count(storage.resolved_swap_devices)}")
        ancestry = classify_storage(storage, runner) if basic.container is False else None
        print(f"  Unencrypted storage ancestry: {display(ancestry)}")
        snapshots = collect_snapshots(runner, host_confirmed=basic.container is False)
        print(f"  Root snapshot layout: {display(snapshots.snapshot_layout)}")
        print(f"  Running root is Btrfs default: {display(snapshots.root_is_default)}")
        print(f"  Snapper root configuration: {display(snapshots.snapper_root)}")
        print(f"  Snapper recognizes active root snapshot: {display(snapshots.snapper_active)}")
        print(f"  Boot entry matches active snapshot: {display(snapshots.current_entry_matches)}")
        print(f"  Zypper snapshot plugin installed: {display(snapshots.zypp_plugin_installed)}")
        print(f"  sdbootutil snapshot plugin installed: {display(snapshots.sdboot_plugin_installed)}")
        baseline = BaselineEvidence(
            architecture=basic.architecture, uefi=basic.uefi,
            active_bootloader=basic.active_bootloader, root_btrfs=basic.root_btrfs,
            native_snapshot_integration=snapshot_integration(snapshots),
            storage_unencrypted=ancestry, secure_boot=basic.secure_boot,
        )
        issues = evaluate_baseline(baseline)
        if issues:
            print("  Required baseline findings (current/expected):")
            for issue in issues:
                print(f"    {issue.feature}: {display(issue.actual)} / {display(issue.expected)}")
            print("  Resolve required findings in the underlying openSUSE installation.")
        else:
            print("  Required boot and storage baseline: observed")
        network = collect_network(runner, sources, host_confirmed=basic.container is False)
        print(f"  NetworkManager active: {display(network.networkmanager_active)}")
        for source in sources:
            print(f"  {source.name} HTTPS metadata reachable: {display(network.source_reachability[source.name])}")
        required_sources = {"dux-dms", "dux-repo"}
        reachable = all(network.source_reachability.get(name) is True for name in required_sources)
        checks_ok = (not issues and ancestry is True and basic.container is False and
                     authorization is True and network.networkmanager_active is True and
                     reachable and
                     shutil.which("zypper") is not None and shutil.which("rpm") is not None)
        if checks_ok:
            print("  Required baseline, network and installer prerequisites: ready")
        else:
            print("  Preflight failed; resolve the unknown or failed checks above before installation.", file=sys.stderr)
        sys.stdout.flush()
        return 0 if checks_ok else 3

    print(
        "Installer unavailable: the preflight and installation modules are still "
        "under development. No system changes were made.",
        file=sys.stderr,
    )
    return 3


if __name__ == "__main__":
    raise SystemExit(main())
