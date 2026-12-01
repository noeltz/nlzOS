"""Installer entry point for a reviewed openSUSE Tumbleweed desktop setup."""

import argparse
import os
import platform
from pathlib import Path
import pwd
import shutil
import subprocess
import sys

from config import ConfigError, load_config
from evidence import run_read_only
from sources import SourceManifestError, load_sources
from package_inventory import query_rpm
from package_manifest import PROFILES, inspect_manifest, selected_packages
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
from wallpaper import seed_wallpaper


MODULES = ("packages", "user-config", "session", "system")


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


def _configure_user(project_root: Path, config, *, include_personal_tools: bool = False, reapply: bool = False) -> str:
    sources = load_sources(project_root / "packages/sources.toml")
    packages = inspect_manifest(project_root / "packages/manifest.toml", sources)
    names = {name for name, _source in selected_packages(packages, set(PROFILES))}
    components = load_component_manifest(project_root / "config/components.toml", names,
                                         set(PROFILES))
    binding = load_dotfile_binding(project_root / "config/dotfiles.toml")
    home, config_home, state_home, data_home = _user_paths()
    ready, missing = _required_base_installed(packages)
    if not ready:
        raise UserConfigError("Required base packages are not installed: " + ", ".join(missing))
    source = lambda resume: prepare_dotfiles_source(binding.repository, binding.branch,
                                                    data_home / "chezmoi", resume)
    result = run_user_config(
        user=config.user, home=home, config_home=config_home,
        state_home=state_home, source=source, binding=binding,
        components=components, profiles=set(config.profiles),
        query=lambda name: query_rpm(name, run_read_only), packages_verified=True,
        include_personal_tools=include_personal_tools, reapply=reapply,
    )
    if result == "complete" and not reapply:
        if seed_wallpaper(project_root / "assets/start-dark.webp", config_home, state_home, data_home):
            print("Seeded the nlzOS wallpaper for the first DMS session.")
    return result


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


def _finish_session() -> int:
    try:
        print(f"Session: {_configure_session()}")
    except (OSError, SessionLinkError) as exc:
        print(f"Desktop setup paused: {exc}", file=sys.stderr)
        return 7
    return 0


def _finish_system(project_root: Path, *, terminal: bool) -> int:
    try:
        print(f"System setup: {prepare_greetd(project_root, terminal=terminal)}")
    except (OSError, SystemSetupError) as exc:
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


def _finish_desktop(project_root: Path, *, terminal: bool) -> int:
    return _finish_session() or _finish_system(project_root, terminal=terminal)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Set up nlzOS on openSUSE Tumbleweed.", allow_abbrev=False)
    parser.add_argument("--config", type=Path, help="path to installer TOML configuration")
    parser.add_argument("--module", choices=MODULES, help="run one supported installer module")
    parser.add_argument("--include-personal-tools", action="store_true")
    parser.add_argument("--reapply-user-config", action="store_true")
    parser.epilog = "Package targets are declared in packages/manifest.toml; Base is always included."
    args = parser.parse_args(argv)
    if args.include_personal_tools and args.module not in (None, "user-config"):
        print("--include-personal-tools is valid only with user-config/default flow.", file=sys.stderr)
        return 2
    if args.reapply_user_config and args.module not in (None, "user-config"):
        print("--reapply-user-config is valid only with user-config/default flow.", file=sys.stderr)
        return 2
    try:
        config = load_config(args.config, real_uid=os.getuid())
    except ConfigError as exc:
        print(f"Invalid installer input: {exc}", file=sys.stderr)
        return 2
    try:
        supported = (platform.system() == "Linux" and platform.machine() == "x86_64"
                     and platform.freedesktop_os_release().get("ID") == "opensuse-tumbleweed")
    except OSError:
        supported = False
    if not supported:
        print("This installer requires openSUSE Tumbleweed on x86_64.", file=sys.stderr)
        return 3
    project_root = Path(__file__).resolve().parent.parent
    if args.module in ("user-config", None):
        if args.module is None:
            # Default flow continues through package installation below.
            pass
        else:
            try:
                print(f"User configuration: {_configure_user(project_root, config, include_personal_tools=args.include_personal_tools, reapply=args.reapply_user_config)}")
                return 0
            except (OSError, ValueError, KeyError, UserConfigError) as exc:
                print(f"User configuration unavailable: {exc}", file=sys.stderr)
                return 3
    if args.module == "session":
        return _finish_session()
    if args.module == "system":
        return _finish_system(project_root, terminal=sys.stdin.isatty() and sys.stdout.isatty())
    try:
        sources = load_sources(project_root / "packages/sources.toml")
        manifest = inspect_manifest(project_root / "packages/manifest.toml", sources)
    except (ValueError, SourceManifestError) as exc:
        print(f"Invalid package or source manifest: {exc}", file=sys.stderr)
        return 3
    profiles = set(config.profiles)
    zypper, sudo = shutil.which("zypper"), shutil.which("sudo")
    if not zypper or not sudo:
        print("The packages module requires zypper and sudo from openSUSE.", file=sys.stderr)
        return 3
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        print("Run the packages module in a terminal so Zypper can show and confirm its plan.", file=sys.stderr)
        return 3
    listing = subprocess.run((zypper, "--no-color", "--no-refresh", "repos", "--uri"), capture_output=True, text=True, check=False)
    if listing.returncode:
        print("Cannot inspect configured Zypper repositories.", file=sys.stderr); return 3
    try:
        records = parse_repository_table(listing.stdout)
        required = _selected_external_sources(manifest, profiles)
        chosen = tuple(source for source in sources if source.name in required)
        outcomes = reconcile_repositories(chosen, terminal=True, zypper=zypper, sudo=sudo)
        ready = {item.alias for item in outcomes if item.state == "ready"}
        if ready != required:
            for item in outcomes:
                if item.state != "ready":
                    print(f"Repository {item.alias} ({item.state}): {item.detail}", file=sys.stderr)
            for alias in sorted(required - {item.alias for item in outcomes}):
                print(f"Repository {alias}: no reconciliation result.", file=sys.stderr)
            return 3
        listing = subprocess.run((zypper, "--no-color", "--no-refresh", "repos", "--uri"), capture_output=True, text=True, check=False)
        if listing.returncode:
            raise RepositoryError("Cannot inspect configured Zypper repositories after reconciliation.")
        records = parse_repository_table(listing.stdout)
        result = run_package_module(manifest, sources, profiles, records, ready,
            lambda name: query_rpm(name, run_read_only), terminal=True,
            run=subprocess.run, zypper=zypper, sudo=sudo)
    except (RepositoryError, OSError, ValueError) as exc:
        print(f"Package setup failed: {exc}", file=sys.stderr); return 3
    for message in result.messages: print(message)
    if args.module == "packages" or result.exit_code != 0: return result.exit_code
    onlyoffice_ok, detail = install_onlyoffice(); print(f"ONLYOFFICE: {detail}")
    if not onlyoffice_ok: return 7
    try:
        print(f"User configuration: {_configure_user(project_root, config, include_personal_tools=args.include_personal_tools, reapply=args.reapply_user_config)}")
    except (OSError, ValueError, KeyError, UserConfigError) as exc:
        print(f"Desktop setup paused: {exc}", file=sys.stderr); return 7
    completion = _finish_desktop(project_root, terminal=True)
    return completion or result.exit_code


if __name__ == "__main__":
    raise SystemExit(main())
