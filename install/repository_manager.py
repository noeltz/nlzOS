"""Reconcile approved Zypper repositories after independent trust checks."""

from dataclasses import dataclass
import os
import re
import shutil
import subprocess
from typing import Callable


_ALIAS = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]*")


class RepositoryError(ValueError):
    pass


@dataclass(frozen=True)
class RepositoryRecord:
    alias: str
    name: str
    enabled: bool
    gpg_checked: bool
    autorefresh: bool
    uri: str


@dataclass(frozen=True)
class RepositoryResult:
    alias: str
    state: str  # ready, blocked, or failed
    detail: str


def parse_repository_table(output: str) -> tuple[RepositoryRecord, ...]:
    """Parse `zypper repos --uri` under the stable C-locale table format."""
    result: list[RepositoryRecord] = []
    seen: set[str] = set()
    for line in output.splitlines():
        columns = [part.strip() for part in line.split("|")]
        if len(columns) < 7 or not columns[0].isdigit():
            continue
        alias, name, enabled, gpg, refresh, uri = columns[1], columns[2], columns[3], columns[4], columns[5], columns[-1]
        if not alias or not name or not uri or alias in seen:
            raise RepositoryError("Zypper returned an ambiguous repository list.")
        seen.add(alias)
        result.append(RepositoryRecord(
            alias=alias,
            name=name,
            enabled=enabled.casefold() == "yes",
            gpg_checked=gpg.casefold().endswith("yes"),
            autorefresh=refresh.casefold() == "yes",
            uri=uri,
        ))
    if not result:
        raise RepositoryError("Zypper returned no parseable repositories.")
    return tuple(result)


def source_uri_matches(expected: str, observed: str) -> bool:
    if expected == observed:
        return True
    # libzypp may print the expanded architecture after substituting its
    # repository variable. Only accept the x86-64 expansion for this project.
    return "$basearch" in expected and expected.replace("$basearch", "x86_64") == observed


def _inspect(source, records: tuple[RepositoryRecord, ...]) -> tuple[str, str]:
    if not _ALIAS.fullmatch(source.name):
        raise RepositoryError(f"Invalid approved repository alias: {source.name}.")
    matches = [item for item in records if item.alias == source.name]
    same_uri = [item for item in records if source_uri_matches(source.base_url, item.uri)]
    if not matches:
        if same_uri:
            return "blocked", f"The approved URL is already registered under another alias: {same_uri[0].alias}."
        if any(item.alias == source.name for item in records):
            return "blocked", "The repository alias is already in use."
        return "add", "Approved source is not configured."
    record = matches[0]
    if not source_uri_matches(source.base_url, record.uri):
        return "blocked", "The repository alias points to a different URL."
    if not record.enabled:
        return "blocked", "The matching repository is disabled; resolve this repository conflict manually."
    if not record.gpg_checked:
        return "blocked", "The matching repository has package signature checks disabled."
    return "ready", "Matching enabled repository with GPG checks."


def _capture(command: tuple[str, ...], run: Callable) -> subprocess.CompletedProcess:
    return run(command, capture_output=True, text=True, check=False,
               env=dict(os.environ, LC_ALL="C"))


def reconcile_repositories(
    sources: tuple,
    verified_sources: set[str],
    *,
    terminal: bool,
    run: Callable = subprocess.run,
    zypper: str | None = None,
    sudo: str | None = None,
) -> tuple[RepositoryResult, ...]:
    """Add missing repositories only after caller verifies signed metadata.

    Zypper owns its normal key trust prompt and repository refresh. This helper
    never disables GPG checks, automatically imports keys, or removes/rewrites
    conflicting repositories.
    """
    if not terminal:
        raise RepositoryError("Repository setup needs an interactive terminal for Zypper's trust prompt.")
    zypper_path = zypper or shutil.which("zypper")
    sudo_path = sudo or shutil.which("sudo")
    if not zypper_path or not sudo_path:
        raise RepositoryError("The required zypper or sudo executable is unavailable.")
    source_map = {item.name: item for item in sources}
    if len(source_map) != len(sources):
        raise RepositoryError("The approved repository manifest contains duplicate aliases.")
    if not verified_sources.issubset(source_map):
        raise RepositoryError("Trust evidence refers to an unknown repository.")

    listing = _capture((zypper_path, "--no-color", "--no-refresh", "repos", "--uri"), run)
    if listing.returncode != 0:
        raise RepositoryError("Cannot inspect current Zypper repositories.")
    records = parse_repository_table(listing.stdout)
    outcomes: list[RepositoryResult] = []
    for source in sources:
        if source.name not in verified_sources:
            outcomes.append(RepositoryResult(source.name, "blocked", "Source metadata trust has not been verified."))
            continue
        action, detail = _inspect(source, records)
        if action == "blocked":
            outcomes.append(RepositoryResult(source.name, "blocked", detail))
            continue

        if action == "add":
            add = run((sudo_path, "--", zypper_path, "--no-color", "addrepo", "--refresh",
                       source.base_url, source.name), check=False)
            if add.returncode != 0:
                outcomes.append(RepositoryResult(source.name, "failed", "Zypper could not add the repository."))
                continue

        refresh = run((sudo_path, "--", zypper_path, "--no-color", "refresh", source.name), check=False)
        if refresh.returncode != 0:
            outcomes.append(RepositoryResult(source.name, "failed", "Zypper could not refresh the signed repository metadata."))
            continue

        updated = _capture((zypper_path, "--no-color", "--no-refresh", "repos", "--uri"), run)
        if updated.returncode != 0:
            outcomes.append(RepositoryResult(source.name, "failed", "Cannot verify the repository after refresh."))
            continue
        after = parse_repository_table(updated.stdout)
        state, detail = _inspect(source, after)
        outcomes.append(RepositoryResult(source.name, "ready" if state == "ready" else "failed", detail))
        records = after
    return tuple(outcomes)
