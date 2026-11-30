"""Pure planning helpers; no package manager action is performed here."""

from dataclasses import dataclass
from typing import Callable


class PlanError(ValueError):
    pass


@dataclass(frozen=True)
class RpmPlan:
    present_unverified: tuple[str, ...]
    missing: tuple[str, ...]
    unknown: tuple[str, ...]


def plan_official_rpms(manifest, selected_profiles: set[str], query: Callable) -> RpmPlan:
    """Recheck desired ordinary RPMs; do not infer source or vendor validity."""
    if manifest.status != "ready" or manifest.unresolved:
        raise PlanError("Package manifest is incomplete; installation is blocked.")
    if not selected_profiles.issubset(manifest.profiles):
        raise PlanError("Unknown package profile.")
    # Detailed source and condition handling is intentionally not implemented.
    if manifest.artifacts or any(
        set(item.profiles) & (selected_profiles | {"base"}) for item in manifest.packages
    ):
        raise PlanError("Detailed package and artifact resolution is not implemented.")
    wanted = set(manifest.profiles["base"])
    for profile in selected_profiles:
        wanted.update(manifest.profiles[profile])
    present, missing, unknown = [], [], []
    for name in sorted(wanted):
        state = query(name).state
        if state == "installed":
            present.append(name)
        elif state == "absent":
            missing.append(name)
        else:
            unknown.append(name)
    return RpmPlan(tuple(present), tuple(missing), tuple(unknown))


@dataclass(frozen=True)
class SourceCandidate:
    availability: str  # available, not-found, or error
    trusted: bool | None
    suitable: bool | None = None


@dataclass(frozen=True)
class SourceSelection:
    state: str  # selected, not-required, or blocked
    source: str | None
    detail: str


@dataclass(frozen=True)
class DetailedReconciliation:
    install: tuple[tuple[str, str], ...]
    present_unverified: tuple[tuple[str, str | None], ...]
    deferred: tuple[tuple[str, str], ...]
    blocked: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class PackageReconciliation:
    official: RpmPlan
    detailed: DetailedReconciliation
    pending_artifacts: tuple[str, ...]


def select_package_source(package, candidates: dict[str, SourceCandidate], *, condition: bool | None = None) -> SourceSelection:
    """Choose the first trusted suitable source; never fall back on unknowns."""
    if package.condition is not None:
        if type(condition) is not bool:
            return SourceSelection("blocked", None, "Package condition is unknown.")
        if not condition:
            return SourceSelection("not-required", None, "Package condition is false.")
    for name in package.source_order:
        candidate = candidates.get(name)
        if candidate is None or candidate.trusted is not True:
            return SourceSelection("blocked", None, f"Source trust is not verified: {name}.")
        if candidate.availability == "available":
            if candidate.suitable is True:
                return SourceSelection("selected", name, "First trusted suitable source.")
            if candidate.suitable is False:
                continue
            return SourceSelection("blocked", None, f"Package suitability is unresolved: {name}.")
        if candidate.availability != "not-found":
            return SourceSelection("blocked", None, f"Source availability is unresolved: {name}.")
    return SourceSelection("blocked", None, "Package was not found in any assigned source.")


def reconcile_detailed_rpms(manifest, selected_profiles: set[str], query: Callable,
                            candidates: dict[str, dict[str, SourceCandidate]],
                            conditions: dict[str, bool | None]) -> DetailedReconciliation:
    """Plan detailed RPMs while retaining unknowns and optional failures.

    Package presence is never treated as source verification. The result is an
    intermediate plan and is not sufficient to authorize a transaction.
    """
    if manifest.status != "ready" or manifest.unresolved:
        raise PlanError("Package manifest is incomplete; installation is blocked.")
    if not selected_profiles.issubset(manifest.profiles):
        raise PlanError("Unknown package profile.")
    active_profiles = selected_profiles | {"base"}
    install, present, deferred, blocked = [], [], [], []
    for package in manifest.packages:
        if not (set(package.profiles) & active_profiles):
            continue
        inventory = query(package.name)
        if inventory.state == "installed":
            # Installed RPMs need source verification below, but their provider
            # does not have to remain in today's repository metadata.
            selected = select_package_source(
                package, candidates.get(package.name, {}),
                condition=conditions.get(package.condition) if package.condition else None,
            )
            present.append((package.name, selected.source))
            continue
        if inventory.state != "absent":
            (blocked if package.required else deferred).append(
                (package.name, "Installed RPM state is unknown."))
            continue
        condition = conditions.get(package.condition) if package.condition else None
        selected = select_package_source(package, candidates.get(package.name, {}), condition=condition)
        if selected.state == "not-required":
            continue
        if selected.state != "selected":
            (blocked if package.required else deferred).append((package.name, selected.detail))
            continue
        install.append((package.name, selected.source))
    return DetailedReconciliation(tuple(install), tuple(present), tuple(deferred), tuple(blocked))


def reconcile_package_set(manifest, selected_profiles: set[str], query: Callable,
                          candidates: dict[str, dict[str, SourceCandidate]],
                          conditions: dict[str, bool | None]) -> PackageReconciliation:
    """Build a complete inventory view without claiming transaction readiness."""
    if manifest.status != "ready" or manifest.unresolved:
        raise PlanError("Package manifest is incomplete; installation is blocked.")
    if not selected_profiles.issubset(manifest.profiles):
        raise PlanError("Unknown package profile.")
    active_profiles = selected_profiles | {"base"}
    wanted = set()
    for profile in active_profiles:
        wanted.update(manifest.profiles[profile])
    present, missing, unknown = [], [], []
    for name in sorted(wanted):
        state = query(name).state
        if state == "installed":
            present.append(name)
        elif state == "absent":
            missing.append(name)
        else:
            unknown.append(name)
    detailed = reconcile_detailed_rpms(manifest, selected_profiles, query, candidates, conditions)
    pending = tuple(artifact.name for artifact in manifest.artifacts
                    if set(artifact.profiles) & active_profiles)
    return PackageReconciliation(RpmPlan(tuple(present), tuple(missing), tuple(unknown)), detailed, pending)
