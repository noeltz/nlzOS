#!/usr/bin/env python3
"""Resolve detailed approved RPM sources without installing packages."""

from configparser import ConfigParser
from pathlib import Path
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from install.package_manifest import inspect_manifest
from install.sources import load_sources


OFFICIAL_REPOS = {
    "download.opensuse.org-non-oss": "http://download.opensuse.org/tumbleweed/repo/non-oss/",
    "download.opensuse.org-oss": "http://download.opensuse.org/tumbleweed/repo/oss/",
    "download.opensuse.org-tumbleweed": "http://download.opensuse.org/update/tumbleweed/",
}
SOURCE_EVIDENCE = ROOT / "scripts" / "ap-01-source-evidence.sh"
BRAVE_EVIDENCE = ROOT / "scripts" / "ap-03-brave-source-evidence.sh"
NO_PROVIDER = re.compile(r"No provider of ['\"]?([^'\"\s]+)", re.IGNORECASE)
REMOVAL = re.compile(
    r"^The following (?:[1-9][0-9]* )?packages? (?:(?:is|are) going to be|will be) removed:",
    re.IGNORECASE | re.MULTILINE,
)
HASH_LINE = re.compile(r"^repomd SHA-256: ([0-9a-f]{64})$", re.MULTILINE)


class ResearchError(RuntimeError):
    pass


def command_output(args, *, input_text=None):
    env = dict(os.environ, LC_ALL="C")
    try:
        return subprocess.run(
            args, input=input_text, capture_output=True, text=True,
            env=env, check=False,
        )
    except OSError as exc:
        raise ResearchError(f"Cannot run {args[0]}: {exc}") from exc


def read_repositories(zypper):
    result = command_output((zypper, "--non-interactive", "--no-refresh", "repos", "--uri"))
    if result.returncode:
        raise ResearchError(f"Cannot read Zypper repositories: {result.stderr.strip()}")
    rows = {}
    for line in result.stdout.splitlines():
        columns = [part.strip() for part in line.split("|")]
        if len(columns) < 7 or not columns[0].isdigit():
            continue
        rows[columns[1]] = (columns[3], columns[4], columns[-1])
    for alias, expected_uri in OFFICIAL_REPOS.items():
        actual = rows.get(alias)
        if actual is None:
            raise ResearchError(f"Required Tumbleweed repository is missing: {alias}.")
        enabled, gpg_check, uri = actual
        if enabled.lower() != "yes" or not gpg_check.endswith("Yes") or uri != expected_uri:
            raise ResearchError(
                f"Repository {alias} differs from the expected enabled, GPG-checked source: "
                f"enabled={enabled!r}, GPG={gpg_check!r}, URL={uri!r}."
            )
    for alias in ("dux-dms", "dux-repo", "brave-browser"):
        if alias in rows:
            raise ResearchError(f"A repository already uses temporary research alias {alias}.")
    return rows


def approved_sources(sources):
    by_name = {source.name: source for source in sources}
    expected = {
        "dux-dms": (
            "https://download.opensuse.org/repositories/home:/duxlabs-dev:/dms/openSUSE_Tumbleweed",
            "https://build.opensuse.org/projects/home:duxlabs-dev/signing_keys/download?kind=gpg",
            "0AB84258D6548122BBE6231F4691CFF5A73F311C",
        ),
        "dux-repo": (
            "https://download.opensuse.org/repositories/home:/duxlabs-dev:/dux-repo/openSUSE_Tumbleweed",
            "https://build.opensuse.org/projects/home:duxlabs-dev/signing_keys/download?kind=gpg",
            "0AB84258D6548122BBE6231F4691CFF5A73F311C",
        ),
        "brave-origin": (
            "https://brave-browser-rpm-release.s3.brave.com/$basearch",
            "https://brave.com/signing-keys/",
            "DBF1A116C220B8C7164F98230686B78420038257",
        ),
    }
    for name, (url, reference, fingerprint) in expected.items():
        source = by_name.get(name)
        if (source is None or source.base_url != url or source.reference_url != reference or
                source.fingerprint != fingerprint):
            raise ResearchError(f"Approved source binding differs from this review helper: {name}.")
    return by_name


def verify_source_evidence(script, label, *, expected_count):
    print(f"\n=== {label} signature evidence ===")
    result = command_output(("bash", str(script)))
    combined = result.stdout + result.stderr
    print(combined, end="" if combined.endswith("\n") else "\n")
    if result.returncode:
        raise ResearchError(f"{label} source evidence failed with exit {result.returncode}.")
    hashes = HASH_LINE.findall(combined)
    if len(hashes) != expected_count:
        raise ResearchError(f"{label} evidence returned {len(hashes)} repomd hashes; expected {expected_count}.")
    return hashes


def write_repo(directory, alias, name, base_url, *, metadata_signature=True):
    repo_gpgcheck = "1" if metadata_signature else "0"
    gpgcheck = "1" if metadata_signature else "0"
    content = (
        f"[{alias}]\n"
        f"name={name}\n"
        "enabled=1\n"
        "autorefresh=0\n"
        f"baseurl={base_url}\n"
        "type=rpm-md\n"
        f"gpgcheck={gpgcheck}\n"
        f"repo_gpgcheck={repo_gpgcheck}\n"
        "pkg_gpgcheck=1\n"
    )
    (directory / f"{alias}.repo").write_text(content, encoding="utf-8")


def make_repo_directory(path, source_map):
    for alias, uri in OFFICIAL_REPOS.items():
        write_repo(path, alias, alias, uri, metadata_signature=True)
    write_repo(path, "dux-dms", "nlzOS Dux DMS (temporary research)",
               source_map["dux-dms"].base_url, metadata_signature=False)
    write_repo(path, "dux-repo", "nlzOS Dux Repo (temporary research)",
               source_map["dux-repo"].base_url, metadata_signature=False)
    write_repo(path, "brave-browser", "Brave Origin (temporary research)",
               source_map["brave-origin"].base_url, metadata_signature=False)


def zypper_cache_dirs():
    config = ConfigParser(interpolation=None)
    config_files = []
    zypp_conf = os.environ.get("ZYPP_CONF")
    if zypp_conf:
        config_files.append(Path(zypp_conf))
    else:
        config_files.append(Path("/usr/etc/zypp/zypp.conf"))
        config_files.extend(sorted(Path("/usr/etc/zypp/zypp.conf.d").glob("*.conf")))
        config_files.append(Path("/etc/zypp/zypp.conf"))
        config_files.extend(sorted(Path("/etc/zypp/zypp.conf.d").glob("*.conf")))
    config.read([str(path) for path in config_files if path.is_file()])
    cachedir = config.get("main", "cachedir", fallback="/var/cache/zypp")
    rawdir = config.get("main", "metadatadir", fallback="{cachedir}/raw")
    rawdir = rawdir.replace("{cachedir}", cachedir)
    return Path(rawdir)


def check_cached_repomd(alias, expected_hash, raw_cache):
    candidates = (
        raw_cache / alias / "repodata" / "repomd.xml",
        raw_cache / alias / "repomd.xml",
    )
    path = next((candidate for candidate in candidates if candidate.is_file()), None)
    if path is None:
        raise ResearchError(f"Cannot find refreshed repomd.xml in the Zypper cache for {alias}.")
    observed = hashlib.sha256(path.read_bytes()).hexdigest()
    if observed != expected_hash:
        raise ResearchError(
            f"The Zypper cache for {alias} does not match the GPG-verified repomd.xml "
            f"(expected {expected_hash}, observed {observed})."
        )


def package_result(zypper, sudo, repos_dir, aliases, name, *, from_alias=None, optional=False, extra_names=()):
    command = [
        sudo, "--", zypper, "--reposd-dir", str(repos_dir), "--no-refresh",
        "--non-interactive", "install", "--dry-run", "--details", "--no-recommends",
        "--no-allow-vendor-change", "--no-allow-name-change", "--no-allow-arch-change",
        "--no-allow-downgrade",
    ]
    for alias in aliases:
        command.extend(("--repo", alias))
    if from_alias:
        command.extend(("--from", from_alias))
    command.append(name)
    command.extend(extra_names)
    result = command_output(command, input_text="y\n")
    combined = result.stdout + result.stderr
    if REMOVAL.search(combined):
        state = "blocked-removal-proposed"
    elif re.search(r"^quickshell-git\s*$", combined, re.MULTILINE):
        state = "blocked-excluded-quickshell-git"
    elif from_alias == "brave-browser" and re.search(r"^brave-keyring\s*$", combined, re.MULTILINE):
        state = "blocked-unassigned-brave-keyring"
    elif name == "quickshell" and "not found in package names. Trying capabilities" in combined:
        state = "provider-review-required"
    elif result.returncode == 0:
        state = "resolved"
    elif NO_PROVIDER.search(combined):
        state = "optional-not-found" if optional else "not-found"
    else:
        state = "error"
    print(f"\n=== {name}: {state} ===")
    if from_alias:
        print(f"Requested source: {from_alias}")
    print(f"Zypper exit: {result.returncode}")
    print(combined, end="" if combined.endswith("\n") else "\n")
    return state


def main():
    if not sys.stdin.isatty():
        raise ResearchError("Run this helper in an interactive terminal so sudo authorization stays there.")
    zypper, sudo = shutil.which("zypper"), shutil.which("sudo")
    if not zypper or not sudo:
        raise ResearchError("This host must provide zypper and sudo.")
    try:
        sources = load_sources(ROOT / "packages" / "sources.toml")
        manifest = inspect_manifest(ROOT / "packages" / "manifest.toml", sources)
        if manifest.status != "draft":
            raise ResearchError("This helper is only for research on the current draft manifest.")
        source_map = approved_sources(sources)
        host_repos = read_repositories(zypper)
    except (ValueError, OSError) as exc:
        raise ResearchError(str(exc)) from exc

    print("Read-only detailed source resolver. It performs GPG evidence checks and Zypper dry-runs.")
    print("Temporary repository definitions are removed at exit. No RPMs are downloaded or installed.")
    print("External repomd signatures are independently verified and their cached hashes checked before resolving. Temporary external repos have Zypper GPG checks disabled for this research; no RPM signature is verified by the dry-run.")
    print("Zypper may add metadata to its normal cache; no system repository or key is added.")
    print("\n=== Host repository bindings ===")
    for alias in OFFICIAL_REPOS:
        print(f"{alias}: {host_repos[alias][2]}")

    print("\n[1/4] Authorizing read-only Zypper checks in this terminal...", file=sys.stderr, flush=True)
    auth = subprocess.run((sudo, "-v"), check=False)
    if auth.returncode:
        raise ResearchError("Sudo authorization failed; no source resolution was run.")

    print("[2/4] Verifying Dux and confirmed Brave source metadata signatures...", file=sys.stderr, flush=True)
    dux_hashes = verify_source_evidence(SOURCE_EVIDENCE, "Dux OBS", expected_count=2)
    brave_hashes = verify_source_evidence(BRAVE_EVIDENCE, "Brave Origin", expected_count=1)
    expected_repomd = {
        "dux-dms": dux_hashes[0],
        "dux-repo": dux_hashes[1],
        "brave-browser": brave_hashes[0],
    }

    failures = []
    with tempfile.TemporaryDirectory(prefix="nlzos-ap03-repos-") as temp:
        repos_dir = Path(temp) / "repos.d"
        repos_dir.mkdir(mode=0o700)
        make_repo_directory(repos_dir, source_map)

        print("[3/4] Refreshing only the three approved external metadata indexes...", file=sys.stderr, flush=True)
        refresh = command_output((
            sudo, "--", zypper, "--reposd-dir", str(repos_dir), "--non-interactive",
            "refresh", "--force", "dux-dms", "dux-repo", "brave-browser",
        ))
        print("\n=== Temporary external metadata refresh ===")
        print(refresh.stdout + refresh.stderr, end="")
        if refresh.returncode:
            raise ResearchError(f"Temporary source metadata refresh failed with exit {refresh.returncode}.")
        raw_cache = zypper_cache_dirs()
        for alias, expected in expected_repomd.items():
            check_cached_repomd(alias, expected, raw_cache)
            print(f"{alias}: refreshed cache matches independently verified repomd SHA-256 {expected}")

        print("[4/4] Resolving assigned packages one at a time...", file=sys.stderr, flush=True)
        official_aliases = tuple(OFFICIAL_REPOS)
        all_allowed = official_aliases + ("dux-dms", "dux-repo", "brave-browser")

        # Dux-primary packages: use --from to pin each requested package to its
        # assigned source while leaving approved repositories available for dependencies.
        for name, source in (("dms", "dux-dms"), ("dux-greeter", "dux-repo"),
                             ("dux-search", "dux-repo")):
            state = package_result(
                zypper, sudo, repos_dir, all_allowed, name, from_alias=source,
            )
            if state != "resolved":
                failures.append(f"{name}: {state}")

        state = package_result(
            zypper, sudo, repos_dir, official_aliases + ("dux-dms", "dux-repo"),
            "dux-dms:dms", extra_names=("dux-repo:dux-greeter", "dux-repo:quickshell", "dux-repo:matugen", "download.opensuse.org-oss:libcpptrace1"),
        )
        if state != "resolved":
            failures.append(f"combined DMS, Greeter, Dux Quickshell and Matugen: {state}")

        # SRC-05 official-first checks, separately reported so a missing official
        # package cannot hide the status of another candidate.
        fallback = source_map["dux-repo"].fallback_packages
        package_by_name = {package.name: package for package in manifest.packages}
        for name in fallback:
            package = package_by_name.get(name)
            if package is None:
                continue
            state = package_result(zypper, sudo, repos_dir, official_aliases, name)
            if state == "resolved":
                continue
            if state != "not-found":
                failures.append(f"{name}: official lookup {state}")
                continue
            fallback_state = package_result(
                zypper, sudo, repos_dir, all_allowed, name, from_alias="dux-repo",
                optional=not package.required,
            )
            if fallback_state not in ("resolved", "optional-not-found"):
                failures.append(f"{name}: Dux fallback {fallback_state}")

        brave = next((item for item in manifest.packages if item.name == "brave-origin"), None)
        if brave:
            state = package_result(
                zypper, sudo, repos_dir, official_aliases + ("brave-browser",),
                "brave-origin", from_alias="brave-browser", optional=not brave.required,
            )
            if state not in ("resolved", "optional-not-found"):
                failures.append(f"brave-origin: {state}")

    print("\n=== Source research summary ===")
    if failures:
        print("Unresolved required checks: " + "; ".join(failures))
        return 1
    print("Required Dux and official-first resolver checks completed; optional misses are recorded above.")
    print("This research does not authorize an installation. RPM signatures at transaction time remain required.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except ResearchError as exc:
        print(f"Source research stopped: {exc}", file=sys.stderr)
        raise SystemExit(3)
