"""Read installed RPM state without assuming cache results are installable."""

from dataclasses import dataclass
import re
from typing import Callable


@dataclass(frozen=True)
class InstalledRpm:
    name: str
    epoch_version_release: str
    architecture: str
    vendor: str


@dataclass(frozen=True)
class RpmInventory:
    state: str  # installed, absent, or unknown
    packages: tuple[InstalledRpm, ...] = ()


def query_rpm(name: str, runner: Callable) -> RpmInventory:
    """Query one exact RPM name; an RPM error is never treated as absence."""
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9+_.-]*", name):
        raise ValueError("Invalid RPM name")
    command = ("rpm", "--query", "--queryformat", "%{NAME}\\t%{EPOCHNUM}:%{VERSION}-%{RELEASE}\\t%{ARCH}\\t%{VENDOR}\\n", "--", name)
    result = runner(command)
    if result is None:
        return RpmInventory("unknown")
    if result.returncode == 1 and result.stdout.strip() == f"package {name} is not installed":
        return RpmInventory("absent")
    if result.returncode != 0:
        return RpmInventory("unknown")
    packages = []
    for line in result.stdout.splitlines():
        fields = line.split("\t")
        if len(fields) != 4 or fields[0] != name or any(not field for field in fields):
            return RpmInventory("unknown")
        packages.append(InstalledRpm(*fields))
    return RpmInventory("installed", tuple(packages)) if packages else RpmInventory("unknown")
