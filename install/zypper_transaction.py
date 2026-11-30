"""Preview and run one source-routed Zypper package transaction."""

from dataclasses import dataclass
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from typing import Callable


_PACKAGE = re.compile(r"[A-Za-z0-9][A-Za-z0-9+_.-]*")
_ALIAS = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]*")
_EXCLUDED = frozenset({"dms-git", "niri-git", "quickshell-git"})


class TransactionError(ValueError):
    pass


@dataclass(frozen=True)
class PackageRequest:
    name: str
    repository: str | None  # None means choose only from official Tumbleweed repos.


@dataclass(frozen=True)
class PlannedRpm:
    name: str
    version: str
    architecture: str
    repository: str


@dataclass(frozen=True)
class TransactionPlan:
    install: tuple[PlannedRpm, ...]
    blocked: tuple[str, ...]


@dataclass(frozen=True)
class TransactionResult:
    command_status: int
    verified: tuple[str, ...]
    unresolved: tuple[str, ...]
    exit_code: int


def validate_requests(requests: tuple[PackageRequest, ...], approved_repositories: set[str],
                      official_repositories: set[str]) -> None:
    if not requests:
        raise TransactionError("There are no missing packages to install.")
    seen: set[str] = set()
    for request in requests:
        if (not isinstance(request, PackageRequest) or
                not _PACKAGE.fullmatch(request.name) or
                (request.repository is not None and not _ALIAS.fullmatch(request.repository))):
            raise TransactionError("Invalid source-routed RPM request.")
        if request.repository is None and not official_repositories:
            raise TransactionError("No approved Tumbleweed repositories are available.")
        if request.repository is not None and request.repository not in approved_repositories:
            raise TransactionError(f"Package source is not approved: {request.repository}.")
        if request.name in seen:
            raise TransactionError(f"Duplicate RPM request: {request.name}.")
        seen.add(request.name)


def _command(requests: tuple[PackageRequest, ...], *, zypper: str,
             sudo: str, dry_run: bool,
             official_repositories: tuple[str, ...] = ()) -> tuple[str, ...]:
    command = [sudo, "--", zypper, "--no-color", "--no-refresh"]
    if dry_run:
        # The solver's summary is parsed below. This simulation cannot install
        # packages, and non-interactive mode prevents a hidden terminal prompt.
        command.append("--xmlout")
        command.append("--non-interactive")
    command.extend(("install",))
    if dry_run:
        command.extend(("--dry-run", "--details"))
    command.extend(("--no-recommends", "--no-allow-vendor-change",
                    "--no-allow-name-change", "--no-allow-arch-change",
                    "--no-allow-downgrade"))
    for alias in sorted(official_repositories):
        command.extend(("--from", alias))
    command.extend(item.name if item.repository is None else
                   f"{item.repository}:{item.name}" for item in requests)
    return tuple(command)


def _planned_rpms(xml_output: str, repository_aliases: dict[str, str]) -> tuple[list[PlannedRpm], list[str]]:
    try:
        root = ET.fromstring(xml_output)
    except ET.ParseError as exc:
        raise TransactionError("Zypper did not return a parseable XML transaction plan.") from exc
    summary = root.find(".//install-summary")
    if summary is None:
        raise TransactionError("Zypper XML did not contain an install summary.")
    rpms: list[PlannedRpm] = []
    findings: list[str] = []
    for section in summary:
        if section.tag != "to-install":
            if list(section):
                findings.append(f"Transaction action is not allowed: {section.tag}.")
            continue
        for item in section.findall("solvable"):
            name = item.get("name")
            version = item.get("edition")
            architecture = item.get("arch")
            repository = item.get("repository")
            if not all((name, version, architecture, repository)):
                findings.append("A proposed RPM lacks name, version, architecture, or repository.")
                continue
            repository = repository_aliases.get(repository, repository)
            rpms.append(PlannedRpm(name, version, architecture, repository))
    if not rpms and not findings:
        findings.append("Zypper returned an empty install plan for missing packages.")
    return rpms, findings


def preview_transaction(
    requests: tuple[PackageRequest, ...],
    approved_repositories: set[str],
    official_repositories: set[str],
    *,
    dependency_repositories: set[str] | None = None,
    repository_aliases: dict[str, str] | None = None,
    run: Callable = subprocess.run,
    zypper: str | None = None,
    sudo: str | None = None,
) -> TransactionPlan:
    """Resolve listed packages; dependencies may use official or selected repos."""
    validate_requests(requests, approved_repositories, official_repositories)
    zypper_path = zypper or shutil.which("zypper")
    sudo_path = sudo or shutil.which("sudo")
    if not zypper_path or not sudo_path:
        raise TransactionError("The required zypper or sudo executable is unavailable.")
    result = run(_command(requests, zypper=zypper_path, sudo=sudo_path, dry_run=True,
                           official_repositories=tuple(official_repositories)),
                 capture_output=True, text=True, check=False)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "Zypper could not resolve the package plan.").strip()
        raise TransactionError(detail)
    rpms, blocked = _planned_rpms(result.stdout, repository_aliases or {})
    expected = {item.name: item.repository for item in requests}
    allowed_dependency_repositories = set(dependency_repositories or ())
    allowed_dependency_repositories.update(item.repository for item in requests
                                           if item.repository is not None)
    seen = set()
    for rpm in rpms:
        seen.add(rpm.name)
        if rpm.name in _EXCLUDED:
            blocked.append(f"Excluded package selected: {rpm.name}.")
        if rpm.architecture not in ("x86_64", "noarch"):
            blocked.append(f"Unsupported package architecture: {rpm.name} ({rpm.architecture}).")
        if rpm.name in expected:
            expected_repository = expected[rpm.name]
            if expected_repository is None:
                if rpm.repository not in official_repositories:
                    blocked.append(f"Requested package came from a non-official source: {rpm.name} ({rpm.repository}).")
            elif rpm.repository != expected_repository:
                blocked.append(f"Requested package came from an unexpected source: {rpm.name} ({rpm.repository}).")
        elif rpm.repository not in official_repositories:
            if rpm.repository not in allowed_dependency_repositories:
                blocked.append(f"Dependency repository is not used by the selected package lists: {rpm.name} ({rpm.repository}).")
            if rpm.name in _EXCLUDED:
                blocked.append(f"Excluded dependency selected: {rpm.name}.")
    missing = set(expected) - seen
    for name in sorted(missing):
        blocked.append(f"Requested RPM is absent from Zypper's install plan: {name}.")
    return TransactionPlan(tuple(rpms), tuple(dict.fromkeys(blocked)))


def install_transaction(
    requests: tuple[PackageRequest, ...],
    approved_repositories: set[str],
    official_repositories: set[str],
    *,
    installed: Callable[[str], bool | None],
    terminal: bool | None = None,
    run: Callable = subprocess.run,
    zypper: str | None = None,
    sudo: str | None = None,
) -> TransactionResult:
    """Execute a previously reviewed request set with Zypper's native prompt."""
    validate_requests(requests, approved_repositories, official_repositories)
    interactive = sys.stdin.isatty() if terminal is None else terminal
    if not interactive:
        raise TransactionError("Package installation needs an interactive terminal for Zypper's transaction prompt.")
    for item in requests:
        if installed(item.name) is not False:
            raise TransactionError(f"Package inventory changed or became unknown: {item.name}; refresh the plan.")
    zypper_path = zypper or shutil.which("zypper")
    sudo_path = sudo or shutil.which("sudo")
    if not zypper_path or not sudo_path:
        raise TransactionError("The required zypper or sudo executable is unavailable.")
    try:
        result = run(_command(requests, zypper=zypper_path, sudo=sudo_path, dry_run=False,
                              official_repositories=tuple(official_repositories)), check=False)
        status = int(result.returncode)
    except (OSError, subprocess.SubprocessError, TypeError, ValueError):
        status = 127
    verified: list[str] = []
    unresolved: list[str] = []
    for item in requests:
        try:
            state = installed(item.name)
        except Exception:
            state = None
        if state is True:
            verified.append(item.name)
        else:
            unresolved.append(item.name)
    if status == 0 and not unresolved:
        exit_code = 0
    elif status == 0 and not verified:
        # A declined native confirmation leaves the requested RPMs absent.
        exit_code = 6
    else:
        exit_code = 7 if verified else 5
    return TransactionResult(status, tuple(verified), tuple(unresolved), exit_code)
