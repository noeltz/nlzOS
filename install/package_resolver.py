"""Resolve explicit package/source requests and repository identities."""

import os
import shutil
import subprocess
import xml.etree.ElementTree as ET
from typing import Callable

from repository_manager import RepositoryError, RepositoryRecord


OFFICIAL_REPOSITORIES = {
    "download.opensuse.org-oss": "http://download.opensuse.org/tumbleweed/repo/oss/",
    "download.opensuse.org-non-oss": "http://download.opensuse.org/tumbleweed/repo/non-oss/",
    "download.opensuse.org-tumbleweed": "http://download.opensuse.org/update/tumbleweed/",
}


class ResolutionError(ValueError):
    pass


def official_aliases(records: tuple[RepositoryRecord, ...]) -> tuple[str, ...]:
    mapping = {record.alias: record for record in records}
    aliases = []
    for alias, uri in OFFICIAL_REPOSITORIES.items():
        record = mapping.get(alias)
        if record is None or record.uri != uri or not record.enabled or not record.gpg_checked:
            raise RepositoryError(f"Expected enabled GPG-checked Tumbleweed repository is missing or changed: {alias}.")
        aliases.append(alias)
    official_uris = set(OFFICIAL_REPOSITORIES.values())
    aliases.extend(sorted(record.alias for record in records
                          if record.alias not in aliases and record.uri in official_uris
                          and record.enabled and record.gpg_checked))
    return tuple(aliases)


def repository_label_aliases(records: tuple[RepositoryRecord, ...]) -> dict[str, str]:
    counts: dict[str, int] = {}
    for record in records:
        counts[record.name] = counts.get(record.name, 0) + 1
    result = {record.alias: record.alias for record in records}
    result.update({record.name: record.alias for record in records if counts[record.name] == 1})
    return result


def resolve_package_requests(
    requests: tuple[tuple[str, str], ...],
    official: tuple[str, ...],
    external_aliases: set[str],
    *,
    run: Callable = subprocess.run,
    zypper: str | None = None,
    repository_aliases: dict[str, str] | None = None,
) -> tuple[dict[str, str], dict[str, str]]:
    """Resolve each listed RPM from its listed source, preferring official within `rpm`."""
    zypper_path = zypper or shutil.which("zypper")
    if not zypper_path:
        raise ResolutionError("The zypper executable is unavailable.")
    aliases_by_name = repository_aliases or {}
    official_names = [name for name, source in requests if source == "tumbleweed"]
    external_groups: dict[str, list[str]] = {}
    for name, source in requests:
        if source == "tumbleweed":
            continue
        if source not in external_aliases:
            raise ResolutionError(f"Package list uses an unapproved repository: {source}.")
        external_groups.setdefault(source, []).append(name)

    groups = []
    if official_names:
        groups.append(("tumbleweed", tuple(official_names), official))
    groups.extend((source, tuple(names), (source,)) for source, names in external_groups.items())
    assigned: dict[str, str] = {}
    missing: dict[str, str] = {}
    for source, names, allowed in groups:
        command = [zypper_path, "--xmlout", "--no-color", "--no-refresh", "install",
                   "--dry-run", "--details", "--no-recommends", "--no-allow-vendor-change",
                   "--no-allow-name-change", "--no-allow-arch-change", "--no-allow-downgrade"]
        for alias in allowed:
            command.extend(("--from", alias))
        command.extend(names)
        result = run(tuple(command), capture_output=True, text=True, check=False,
                     env=dict(os.environ, LC_ALL="C"))
        if result.returncode:
            detail = (result.stderr or result.stdout or
                      f"Zypper could not resolve the listed packages from {source}.").strip()
            raise ResolutionError(detail)
        try:
            root = ET.fromstring(result.stdout or "")
        except ET.ParseError as exc:
            raise ResolutionError(f"Zypper returned invalid package-plan XML for {source}.") from exc
        planned = root.findall(".//install-summary/to-install/solvable")
        planned.extend(root.findall(".//install-summary/kept/solvable"))
        found = set()
        for item in planned:
            name, repo = item.get("name"), item.get("repository")
            repo = aliases_by_name.get(repo or "", repo)
            arch = item.get("arch")
            if name in names and arch in ("x86_64", "noarch") and repo in allowed:
                assigned[name] = "tumbleweed" if source == "tumbleweed" else repo
                found.add(name)
        for name in set(names) - found:
            missing[name] = f"Listed package was not present in the Zypper plan from {source}."
    return assigned, missing


def profile_repository_aliases(requests: tuple[tuple[str, str], ...], official: tuple[str, ...],
                               approved_external: set[str]) -> set[str]:
    """Repositories explicitly used by listed packages; dependencies may use these too."""
    return {source for _name, source in requests
            if source != "tumbleweed" and source in approved_external}
