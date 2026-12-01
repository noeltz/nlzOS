"""Run one interactive, source-routed Zypper package transaction."""

from dataclasses import dataclass
import re
import shutil
import subprocess
import sys
from typing import Callable


_PACKAGE = re.compile(r"[A-Za-z0-9][A-Za-z0-9+_.-]*")
_ALIAS = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]*")


class TransactionError(ValueError):
    pass


@dataclass(frozen=True)
class PackageRequest:
    name: str
    repository: str | None  # None means choose only from official Tumbleweed repos.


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
    if not official_repositories <= approved_repositories:
        raise TransactionError("A Tumbleweed repository is not approved.")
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
             sudo: str,
             official_repositories: tuple[str, ...] = ()) -> tuple[str, ...]:
    command = [sudo, "--", zypper, "--no-color", "--no-refresh"]
    command.append("install")
    for alias in sorted(official_repositories):
        command.extend(("--from", alias))
    command.extend(item.name if item.repository is None else
                   f"{item.repository}:{item.name}" for item in requests)
    return tuple(command)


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
    """Run a source-routed request set with Zypper's native prompt."""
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
        result = run(_command(requests, zypper=zypper_path, sudo=sudo_path,
                              official_repositories=tuple(official_repositories)), check=False)
        status = int(result.returncode)
    except (OSError, subprocess.SubprocessError, TypeError, ValueError):
        status = 127
    verified: list[str] = []
    unresolved: list[str] = []
    all_absent = True
    for item in requests:
        try:
            state = installed(item.name)
        except Exception:
            state = None
        if state is True:
            verified.append(item.name)
            all_absent = False
        else:
            unresolved.append(item.name)
            if state is not False:
                all_absent = False
    if status == 0 and not unresolved:
        exit_code = 0
    elif status == 0 and all_absent:
        # A declined confirmation can leave all requested RPMs absent.
        exit_code = 6
    else:
        exit_code = 7 if verified else 5
    return TransactionResult(status, tuple(verified), tuple(unresolved), exit_code)
