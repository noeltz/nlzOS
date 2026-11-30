#!/usr/bin/env python3
"""Read-only package availability research against the laptop's Tumbleweed repos."""

from pathlib import Path
import os
import re
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from install.package_manifest import inspect_manifest
from install.sources import load_sources


OFFICIAL_REPOS = {
    "download.opensuse.org-non-oss": "http://download.opensuse.org/tumbleweed/repo/non-oss/",
    "download.opensuse.org-oss": "http://download.opensuse.org/tumbleweed/repo/oss/",
    "download.opensuse.org-tumbleweed": "http://download.opensuse.org/update/tumbleweed/",
}
NAME_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9+_.-]*\Z")
PROFILE_ORDER = ("base", "development", "gaming", "virtualization")


class ResolverError(RuntimeError):
    pass


def read_repo_rows(zypper: str) -> dict[str, tuple[str, str, str]]:
    env = dict(os.environ, LC_ALL="C")
    result = subprocess.run(
        (zypper, "--non-interactive", "--no-refresh", "repos", "--uri"),
        env=env, capture_output=True, text=True, check=False,
    )
    if result.returncode != 0:
        raise ResolverError(f"Cannot read Zypper repositories: {result.stderr.strip()}")
    repos = {}
    for line in result.stdout.splitlines():
        columns = [part.strip() for part in line.split("|")]
        if len(columns) < 7 or not columns[0].isdigit():
            continue
        alias, enabled, gpg_check, uri = columns[1], columns[3], columns[4], columns[-1]
        repos[alias] = (enabled, gpg_check, uri)
    return repos


def validate_repositories(repos: dict[str, tuple[str, str, str]]) -> tuple[str, ...]:
    for alias, expected_uri in OFFICIAL_REPOS.items():
        actual = repos.get(alias)
        if actual is None:
            raise ResolverError(f"Required official Tumbleweed repository is missing: {alias}.")
        enabled, gpg_check, uri = actual
        if enabled.lower() != "yes" or not gpg_check.endswith("Yes") or uri != expected_uri:
            raise ResolverError(
                f"Repository {alias} does not match the expected enabled, GPG-checked URL. "
                f"Observed enabled={enabled!r}, GPG={gpg_check!r}, URL={uri!r}."
            )
    return tuple(OFFICIAL_REPOS)


def validate_names(names: set[str]) -> tuple[str, ...]:
    if any(not NAME_RE.fullmatch(name) for name in names):
        raise ResolverError("Manifest contains an invalid package ID.")
    return tuple(sorted(names))


def invoke_solver(zypper: str, sudo: str, repos: tuple[str, ...], title: str,
                  package_names: set[str]) -> int:
    names = validate_names(package_names)
    print(f"\n=== {title} ===", flush=True)
    if not names:
        print("No ordinary RPM candidates are listed for this profile.", flush=True)
        return 0
    print("Requested manifest RPM IDs: " + ", ".join(names), flush=True)
    command = [
        sudo, "--", zypper, "--no-refresh", "--non-interactive", "install",
        "--dry-run", "--details", "--no-recommends", "--no-allow-vendor-change",
        "--no-allow-name-change", "--no-allow-arch-change", "--no-allow-downgrade",
    ]
    for alias in repos:
        command.extend(("--repo", alias))
    command.extend(names)
    return subprocess.run(command, check=False).returncode


def main() -> int:
    if not sys.stdin.isatty():
        print("Run this research command in an interactive terminal.", file=sys.stderr)
        return 3
    zypper = shutil.which("zypper")
    sudo = shutil.which("sudo")
    if zypper is None or sudo is None:
        print("This host must provide zypper and sudo.", file=sys.stderr)
        return 3
    try:
        sources = load_sources(ROOT / "packages" / "sources.toml")
        manifest = inspect_manifest(ROOT / "packages" / "manifest.toml", sources)
        if manifest.status != "draft":
            raise ResolverError("This helper is only for package research on the current draft manifest.")
        repos = validate_repositories(read_repo_rows(zypper))
    except (ResolverError, ValueError) as exc:
        print(f"Package research stopped: {exc}", file=sys.stderr)
        return 3

    print("Read-only Zypper resolver research. Cached metadata only; no refresh, repo changes, downloads or package transactions.")
    print("Unresolved manifest requirements remain blocked from installation.")
    try:
        authorization = subprocess.run((sudo, "-v"), check=False)
    except OSError as exc:
        print(f"Cannot authorize the read-only Zypper checks: {exc}", file=sys.stderr)
        return 3
    if authorization.returncode != 0:
        print("Sudo authorization failed; no resolver checks were run.", file=sys.stderr)
        return 3

    ordinary = {profile: set(manifest.profiles[profile]) for profile in PROFILE_ORDER}
    failed = False
    base = ordinary["base"]
    for profile in PROFILE_ORDER:
        if profile == "base":
            wanted = set(base)
        else:
            wanted = base | ordinary[profile]
        result = invoke_solver(zypper, sudo, repos, f"base + {profile}", wanted)
        failed |= result != 0

    official_first = {
        package.name for package in manifest.packages
        if len(package.source_order) > 1 and package.source_order[0] == "tumbleweed"
    }
    result = invoke_solver(
        zypper, sudo, repos, "official-source probes before approved fallbacks", official_first,
    )
    failed |= result != 0
    print("\nDetailed Dux-primary packages and direct artifacts were not resolved by this helper.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
