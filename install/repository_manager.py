"""Reconcile approved Zypper repositories using native signature enforcement."""

from dataclasses import dataclass
import configparser
from pathlib import Path
import os
import re
import shutil
import subprocess
import tempfile
from urllib.parse import urlsplit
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
    priority: int | None = None


@dataclass(frozen=True)
class RepositoryResult:
    alias: str
    state: str  # ready, blocked, or failed
    detail: str


def parse_repository_table(output: str) -> tuple[RepositoryRecord, ...]:
    """Parse `zypper repos --uri` under the stable C-locale table format."""
    result: list[RepositoryRecord] = []
    seen: set[str] = set()
    priority_column = None
    for line in output.splitlines():
        columns = [part.strip() for part in line.split("|")]
        if columns[0] == "#" and "Priority" in columns:
            priority_column = columns.index("Priority")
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
            priority=(int(columns[priority_column]) if priority_column is not None
                      and priority_column < len(columns) and columns[priority_column].isascii()
                      and columns[priority_column].isdigit() else None),
        ))
    if not result:
        raise RepositoryError("Zypper returned no parseable repositories.")
    return tuple(result)


def source_uri_matches(expected: str, observed: str) -> bool:
    expected = expected.removesuffix("/")
    observed = observed.removesuffix("/")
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
    if len(matches) != 1 or len(same_uri) > 1:
        return "blocked", "The repository definition is ambiguous."
    record = matches[0]
    if not source_uri_matches(source.base_url, record.uri):
        return "blocked", "The repository alias points to a different URL."
    if not record.enabled:
        return "blocked", "The matching repository is disabled; resolve this repository conflict manually."
    if not record.gpg_checked:
        return "blocked", "The matching repository has package signature checks disabled."
    priority = getattr(source, "priority", None)
    if priority is not None and (not record.autorefresh or record.priority != priority):
        return "blocked", f"The matching repository must have autorefresh enabled and priority {priority}."
    return "ready", "Matching enabled repository with GPG checks."


def _capture(command: tuple[str, ...], run: Callable) -> subprocess.CompletedProcess:
    return run(command, capture_output=True, text=True, check=False,
               env=dict(os.environ, LC_ALL="C"))


def _valid_https(value: object) -> bool:
    if not isinstance(value, str) or not value or any(c.isspace() or ord(c) < 32 for c in value):
        return False
    try:
        url = urlsplit(value)
        return (url.scheme == "https" and bool(url.hostname) and not url.username
                and not url.password and not url.fragment and url.port != 0)
    except ValueError:
        return False


def _inspect_key_definition(source, repos_dir, required):
    """Fail closed on unreadable or ambiguous repository definitions."""
    repair = f"Inspect {repos_dir} and manually repair the repository definition for {source.name}."
    matches = []
    try:
        directory = Path(repos_dir)
        if not directory.is_dir():
            return f"Cannot inspect repository directory. {repair}"
        for path in directory.glob("*.repo"):
            parser = configparser.RawConfigParser(strict=True, interpolation=None)
            with path.open(encoding="utf-8") as stream:
                parser.read_file(stream)
            if parser.has_section(source.name):
                matches.append(parser[source.name])
        if not matches and not required:
            return None
        if len(matches) != 1:
            return f"Missing or ambiguous repository alias. {repair}"
        section = matches[0]
        if section.get("gpgkey", "").strip() != source.key_url:
            return f"Missing, duplicate, or conflicting gpgkey. {repair}"
        if not source_uri_matches(source.base_url, section.get("baseurl", "").strip()):
            return f"Missing or conflicting baseurl. {repair}"
        if section.get("enabled", "").strip() != "1" or section.get("gpgcheck", "").strip() != "1":
            return f"Repository must enable GPG checks and be enabled. {repair}"
    except (OSError, UnicodeError, configparser.Error, ValueError) as exc:
        return f"Cannot safely inspect repository definitions ({exc}). {repair}"
    return None


def reconcile_repositories(
    sources: tuple,
    *,
    terminal: bool,
    run: Callable = subprocess.run,
    zypper: str | None = None,
    sudo: str | None = None,
    repos_dir: str | Path = "/etc/zypp/repos.d",
) -> tuple[RepositoryResult, ...]:
    """Add and refresh only allowlisted repositories with native GPG checks.

    Zypper owns signature validation and its interactive key trust prompt. This
    helper never disables GPG checks, auto-accepts keys, or removes/rewrites
    conflicting repositories.
    """
    if not terminal:
        raise RepositoryError("Repository setup needs an interactive terminal for Zypper's trust prompt.")
    zypper_path = zypper or shutil.which("zypper")
    sudo_path = sudo or shutil.which("sudo")
    if not zypper_path or not sudo_path:
        raise RepositoryError("The required zypper or sudo executable is unavailable.")
    source_names = {item.name for item in sources}
    if len(source_names) != len(sources):
        raise RepositoryError("The approved repository manifest contains duplicate aliases.")

    for index, source in enumerate(sources):
        if not _ALIAS.fullmatch(source.name):
            raise RepositoryError(f"Invalid approved repository alias: {source.name}.")
        if not _valid_https(source.base_url):
            raise RepositoryError(f"Invalid repository HTTPS URL: {source.name}.")
        key_url = getattr(source, "key_url", None)
        if key_url is not None and not _valid_https(key_url):
            raise RepositoryError(f"Invalid key HTTPS URL: {source.name}.")
        priority = getattr(source, "priority", None)
        if priority is not None and (type(priority) is not int or not 1 <= priority <= 2**31 - 1):
            raise RepositoryError(f"Invalid repository priority: {source.name}.")
        if any(source_uri_matches(source.base_url, other.base_url)
               or source_uri_matches(other.base_url, source.base_url)
               for other in sources[:index]):
            raise RepositoryError("The approved repository manifest contains duplicate URLs.")

    list_command = (zypper_path, "--no-color", "--no-refresh", "repos", "--uri")
    if any(getattr(source, "priority", None) is not None for source in sources):
        list_command += ("--priority",)
    listing = _capture(list_command, run)
    if listing.returncode != 0:
        raise RepositoryError("Cannot inspect current Zypper repositories.")
    records = parse_repository_table(listing.stdout)
    outcomes: list[RepositoryResult] = []
    for source in sources:
        action, detail = _inspect(source, records)
        if getattr(source, "key_url", None) and action != "blocked":
            issue = _inspect_key_definition(source, repos_dir, required=action == "ready")
            if issue:
                action, detail = "blocked", issue
            elif action == "add":
                # An alias hidden from the Zypper listing must not be overwritten.
                issue = _inspect_key_definition(source, repos_dir, required=True)
                if issue is None:
                    action, detail = "blocked", f"Alias exists outside Zypper listing; manually repair {repos_dir}."
        if action == "blocked":
            outcomes.append(RepositoryResult(source.name, "blocked", detail))
            continue

        if action == "add":
            key_url = getattr(source, "key_url", None)
            priority = getattr(source, "priority", None)
            if key_url:
                with tempfile.TemporaryDirectory() as directory:
                    # Zypper reads this file as the invoking privileged user.
                    os.chmod(directory, 0o755)
                    path = os.path.join(directory, "source.repo")
                    with open(path, "w", encoding="utf-8") as repo:
                        repo.write(f"[{source.name}]\nname={source.name}\nbaseurl={source.base_url}\n"
                                   f"enabled=1\nautorefresh=1\ngpgcheck=1\ngpgkey={key_url}\n")
                        if priority is not None:
                            repo.write(f"priority={priority}\n")
                    os.chmod(path, 0o644)
                    add = run((sudo_path, "--", zypper_path, "--no-color", "addrepo", path), check=False)
            else:
                priority_args = ("--priority", str(priority)) if priority is not None else ()
                add = run((sudo_path, "--", zypper_path, "--no-color", "addrepo", "--gpgcheck", "--refresh",
                           *priority_args, source.base_url, source.name), check=False)
            if add.returncode != 0:
                outcomes.append(RepositoryResult(source.name, "failed", "Zypper could not add the repository."))
                continue
            updated = _capture(list_command, run)
            if updated.returncode != 0:
                outcomes.append(RepositoryResult(source.name, "failed", "Cannot verify the repository after add."))
                continue
            records = parse_repository_table(updated.stdout)
            state, detail = _inspect(source, records)
            if state == "ready" and getattr(source, "key_url", None):
                issue = _inspect_key_definition(source, repos_dir, required=True)
                if issue:
                    state, detail = "blocked", issue
            if state != "ready":
                outcomes.append(RepositoryResult(source.name, "failed", detail))
                continue

        refresh = run((sudo_path, "--", zypper_path, "--no-color", "refresh", source.name), check=False)
        if refresh.returncode != 0:
            outcomes.append(RepositoryResult(source.name, "failed", "Zypper could not refresh the signed repository metadata."))
            continue

        updated = _capture(list_command, run)
        if updated.returncode != 0:
            outcomes.append(RepositoryResult(source.name, "failed", "Cannot verify the repository after refresh."))
            continue
        after = parse_repository_table(updated.stdout)
        state, detail = _inspect(source, after)
        if state == "ready" and getattr(source, "key_url", None):
            issue = _inspect_key_definition(source, repos_dir, required=True)
            if issue:
                state, detail = "blocked", issue
        outcomes.append(RepositoryResult(source.name, "ready" if state == "ready" else "failed", detail))
        records = after
    return tuple(outcomes)
