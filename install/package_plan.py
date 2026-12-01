"""Inventory the package names explicitly listed in selected profiles."""

from dataclasses import dataclass
from typing import Callable, Iterable

try:
    from .package_manifest import PackageManifest, selected_packages
except ImportError:  # Direct execution from the install/ entry point.
    from package_manifest import PackageManifest, selected_packages


class PlanError(ValueError):
    pass


@dataclass(frozen=True)
class RpmPlan:
    present: tuple[str, ...]
    missing: tuple[str, ...]
    unknown: tuple[str, ...]


def plan_packages(manifest: PackageManifest, profiles: set[str], query: Callable) -> RpmPlan:
    """Check every listed package once and preserve unknown RPM database state."""
    try:
        names = sorted({name for name, _source in selected_packages(manifest, profiles)})
    except ValueError as exc:
        raise PlanError(str(exc)) from exc
    return inventory_packages(names, query)


def inventory_packages(names: Iterable[str], query: Callable) -> RpmPlan:
    """Classify each distinct RPM name once, in input order."""
    present, missing, unknown = [], [], []
    for name in dict.fromkeys(names):
        state = query(name).state
        if state == "installed":
            present.append(name)
        elif state == "absent":
            missing.append(name)
        else:
            unknown.append(name)
    return RpmPlan(tuple(present), tuple(missing), tuple(unknown))