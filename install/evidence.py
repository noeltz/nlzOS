"""Bounded command runner for read-only installer queries."""

from dataclasses import dataclass
import os
import subprocess


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str


def run_read_only(command: tuple[str, ...]) -> CommandResult | None:
    """Run a fixed read-only command with bounded time; failures stay unknown."""
    environment = os.environ.copy()
    environment.update(LC_ALL="C", SYSTEMD_COLORS="0", SYSTEMD_PAGER="cat")
    environment["PATH"] = os.pathsep.join((environment.get("PATH") or "/usr/bin:/bin", "/usr/sbin", "/sbin"))
    try:
        completed = subprocess.run(
            command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, env=environment,
            timeout=15, check=False,
        )
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None
    return CommandResult(completed.returncode, completed.stdout)
