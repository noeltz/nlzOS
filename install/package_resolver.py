"""Read exact package providers from the active, signature-checked Zypper cache."""

from dataclasses import dataclass
import os
import shutil
import subprocess
import xml.etree.ElementTree as ET
from typing import Callable

from package_plan import SourceCandidate
from repository_manager import RepositoryRecord, RepositoryError


OFFICIAL_REPOSITORIES = {
    "download.opensuse.org-oss": "http://download.opensuse.org/tumbleweed/repo/oss/",
    "download.opensuse.org-non-oss": "http://download.opensuse.org/tumbleweed/repo/non-oss/",
    "download.opensuse.org-tumbleweed": "http://download.opensuse.org/update/tumbleweed/",
}


class ResolutionError(ValueError):
    pass


@dataclass(frozen=True)
class Provider:
    name: str
    version: str
    architecture: str
    repository: str
    installed: bool


def official_aliases(records: tuple[RepositoryRecord, ...]) -> tuple[str, ...]:
    """Require the recorded enabled Tumbleweed repositories before resolving."""
    mapping = {record.alias: record for record in records}
    aliases = []
    for alias, uri in OFFICIAL_REPOSITORIES.items():
        record = mapping.get(alias)
        if record is None or record.uri != uri or not record.enabled or not record.gpg_checked:
            raise RepositoryError(f"Expected enabled GPG-checked Tumbleweed repository is missing or changed: {alias}.")
        aliases.append(alias)
    # openSUSE's installer may leave an additional enabled alias for the same
    # OSS URL. It is the identical signed repository and can appear as a solver
    # provider, so include only exact-URL, enabled, GPG-checked duplicates.
    official_uris = set(OFFICIAL_REPOSITORIES.values())
    aliases.extend(sorted(record.alias for record in records
                          if record.alias not in aliases and record.uri in official_uris
                          and record.enabled and record.gpg_checked))
    return tuple(aliases)


def _search(name: str, aliases: tuple[str, ...], *, run: Callable,
            zypper: str, repository_aliases: dict[str, str] | None = None) -> tuple[Provider, ...]:
    providers = []
    # `search --repo` selects one repository. Repeating the option silently
    # leaves only the last selection on some libzypp versions, which caused
    # official packages found in OSS to look missing when Update was last.
    for alias in aliases:
        command = (zypper, "--xmlout", "--no-color", "--no-refresh", "search",
                   "--type", "package", "--match-exact", "--details", "--repo", alias, name)
        result = run(command, capture_output=True, text=True, check=False,
                     env=dict(os.environ, LC_ALL="C"))
        try:
            root = ET.fromstring(result.stdout or "")
        except ET.ParseError as exc:
            raise ResolutionError(f"Zypper returned invalid package search data for {name} in {alias}.") from exc
        error = root.find(".//message[@type='error']")
        if error is not None:
            detail = " ".join("".join(error.itertext()).split())
            raise ResolutionError(f"Zypper search failed for {name} in {alias}: {detail}")
        search_result = root.find(".//search-result/solvable-list")
        if search_result is None:
            if result.returncode not in (0, 104):
                detail = (result.stderr or result.stdout or f"Zypper search failed for {name} in {alias}.").strip()
                raise ResolutionError(detail)
            continue
        for item in search_result.findall("solvable"):
            if item.get("kind") != "package" or item.get("name") != name:
                continue
            repository = item.get("repository")
            repository = (repository_aliases or {}).get(repository, repository)
            architecture = item.get("arch")
            version = item.get("edition")
            if repository != alias or architecture not in ("x86_64", "noarch") or not version:
                continue
            providers.append(Provider(name, version, architecture, repository,
                                      item.get("status") == "installed"))
    return tuple(providers)


def official_package_routes(names: set[str], aliases: tuple[str, ...], *,
                            run: Callable = subprocess.run,
                            zypper: str | None = None,
                            repository_aliases: dict[str, str] | None = None) -> tuple[dict[str, str], dict[str, str]]:
    """Choose an exact x86-64 provider only from the three official sources."""
    zypper_path = zypper or shutil.which("zypper")
    if not zypper_path:
        raise ResolutionError("The zypper executable is unavailable.")
    routes: dict[str, str] = {}
    missing: dict[str, str] = {}
    for name in sorted(names):
        providers = _search(name, aliases, run=run, zypper=zypper_path,
                            repository_aliases=repository_aliases)
        if not providers:
            missing[name] = "No exact x86-64 or noarch provider in the approved Tumbleweed repositories."
            continue
        # Tumbleweed OSS is the default when present. The tie break is stable
        # and restricted to the fixed official source order.
        rank = {alias: index for index, alias in enumerate(aliases)}
        selected = min(providers, key=lambda item: (rank[item.repository], item.architecture != "x86_64", item.version))
        routes[name] = selected.repository
    return routes, missing


def detailed_source_candidates(
    manifest,
    selected_profiles: set[str],
    aliases: tuple[str, ...],
    trusted_external_aliases: set[str],
    *,
    run: Callable = subprocess.run,
    zypper: str | None = None,
    repository_aliases: dict[str, str] | None = None,
    installed_names: set[str] | None = None,
) -> dict[str, dict[str, SourceCandidate]]:
    """Resolve manifest package names source-by-source with exact package IDs."""
    zypper_path = zypper or shutil.which("zypper")
    if not zypper_path:
        raise ResolutionError("The zypper executable is unavailable.")
    active = selected_profiles | {"base"}
    candidates: dict[str, dict[str, SourceCandidate]] = {}
    cache: dict[tuple[str, tuple[str, ...]], tuple[Provider, ...]] = {}
    for package in manifest.packages:
        if not (set(package.profiles) & active):
            continue
        package_candidates: dict[str, SourceCandidate] = {}
        if package.name in (installed_names or set()):
            # Installed RPMs are checked against their recorded Zypper source
            # later; do not require their old version to remain in live metadata.
            candidates[package.name] = {
                source: SourceCandidate("not-found", True, None)
                for source in package.source_order
            }
            continue
        for source in package.source_order:
            source_aliases = aliases if source == "tumbleweed" else (source,)
            if source != "tumbleweed" and source not in trusted_external_aliases:
                package_candidates[source] = SourceCandidate("error", False, None)
                continue
            key = (package.name, source_aliases)
            if key not in cache:
                cache[key] = _search(package.name, source_aliases, run=run,
                                     zypper=zypper_path, repository_aliases=repository_aliases)
            providers = cache[key]
            package_candidates[source] = SourceCandidate(
                "available" if providers else "not-found", True, True if providers else None,
            )
        candidates[package.name] = package_candidates
    return candidates


def installed_package_sources(names: set[str], *,
                             repository_aliases: dict[str, str],
                             run: Callable = subprocess.run,
                             zypper: str | None = None) -> dict[str, str | None]:
    """Read the installed Zypper provider for each exact package name."""
    zypper_path = zypper or shutil.which("zypper")
    if not zypper_path:
        raise ResolutionError("The zypper executable is unavailable.")
    result: dict[str, str | None] = {}
    for name in sorted(names):
        command = (zypper_path, "--xmlout", "--no-color", "--no-refresh", "search",
                   "--type", "package", "--match-exact", "--details", name)
        response = run(command, capture_output=True, text=True, check=False,
                       env=dict(os.environ, LC_ALL="C"))
        try:
            root = ET.fromstring(response.stdout or "")
        except ET.ParseError as exc:
            raise ResolutionError(f"Zypper returned invalid installed provider data for {name}.") from exc
        rows = [item for item in root.findall(".//search-result/solvable-list/solvable")
                if item.get("kind") == "package" and item.get("name") == name
                and item.get("status") == "installed"]
        if response.returncode not in (0, 104) and not rows:
            detail = (response.stderr or response.stdout or f"Cannot read installed source for {name}.").strip()
            raise ResolutionError(detail)
        repositories = {repository_aliases.get(item.get("repository", ""),
                                                  item.get("repository")) for item in rows}
        result[name] = next(iter(repositories)) if len(repositories) == 1 else None
    return result


def assigned_external_dependencies(sources: tuple) -> dict[str, set[str]]:
    """Map only manifest-assigned external RPMs to their exact Zypper aliases."""
    result: dict[str, set[str]] = {}
    for source in sources:
        for name in (*source.primary_packages, *source.conditional_packages,
                     *source.fallback_packages):
            result.setdefault(name, set()).add(source.name)
    return result


def repository_label_aliases(records: tuple[RepositoryRecord, ...]) -> dict[str, str]:
    """Map only unambiguous Zypper display labels back to repository aliases."""
    counts: dict[str, int] = {}
    for record in records:
        counts[record.name] = counts.get(record.name, 0) + 1
    result = {record.alias: record.alias for record in records}
    result.update({record.name: record.alias for record in records
                   if counts[record.name] == 1})
    return result
