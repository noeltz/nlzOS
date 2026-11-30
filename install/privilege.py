"""Narrow interactive sudo path for read-only preflight evidence.

The user starts the preflight and enters any sudo password in their own
terminal. This module never accepts credentials as data or invokes a shell.
"""

from dataclasses import dataclass
import re
import subprocess
import sys
from typing import Callable


_ALLOWED = {
    ("bootctl", "--no-pager", "status"): "/usr/bin/bootctl",
    ("btrfs", "subvolume", "get-default", "/"): "/usr/sbin/btrfs",
    ("snapper", "--no-dbus", "--jsonout", "list-configs"): "/usr/bin/snapper",
    ("snapper", "--no-dbus", "--jsonout", "-c", "root", "list", "--disable-used-space"): "/usr/bin/snapper",
}


def privileged_command(command: tuple[str, ...]) -> tuple[str, ...] | None:
    """Map only known read-only commands to absolute privileged executables."""
    executable = _ALLOWED.get(command)
    if executable:
        return (executable, *command[1:])
    if len(command) == 3 and command[:2] == ("sdbootutil", "list-entries") and re.fullmatch(r"[1-9][0-9]*", command[2]):
        return ("/usr/bin/sdbootutil", *command[1:])
    if (len(command) == 5 and command[:4] == ("blkid", "--output", "device", "--match-token") and
        re.fullmatch(r"(?:UUID|LABEL|PARTUUID|PARTLABEL)=[^\x00\r\n]+", command[4])):
        return ("/usr/sbin/blkid", *command[1:])
    return None


@dataclass(frozen=True)
class PrivilegedResult:
    returncode: int
    stdout: str


class PrivilegeSession:
    """Authorize once and retry only approved reads with sudo."""

    def __init__(self, *, terminal: bool | None = None, run: Callable = subprocess.run):
        self.terminal = sys.stdin.isatty() if terminal is None else terminal
        self.run = run
        self.authorized = False

    def authorize(self) -> bool:
        if not self.terminal:
            return False
        try:
            result = self.run(("/usr/bin/sudo", "-v"), check=False)
        except (OSError, subprocess.SubprocessError):
            return False
        self.authorized = result.returncode == 0
        return self.authorized

    def read(self, command: tuple[str, ...]) -> PrivilegedResult | None:
        executable = privileged_command(command)
        if not self.authorized or executable is None:
            return None
        try:
            result = self.run(("/usr/bin/sudo", "--", *executable), stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, text=True, timeout=30, check=False)
        except (OSError, subprocess.SubprocessError, UnicodeError):
            return None
        return PrivilegedResult(result.returncode, result.stdout)


def with_privileged_fallback(normal_runner: Callable, session: PrivilegeSession) -> Callable:
    """Try the ordinary read first; retry only allowlisted failures with sudo."""
    def run(command: tuple[str, ...]):
        result = normal_runner(command)
        if result is not None and result.returncode == 0:
            return result
        privileged = session.read(command)
        return privileged if privileged is not None else result
    return run
