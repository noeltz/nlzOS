"""Inventory, resolve, preview and install one profile's RPM package set."""

from dataclasses import dataclass
import threading
from typing import Callable

from package_inventory import RpmInventory
from package_plan import PlanError, reconcile_package_set
from package_resolver import (
    ResolutionError,
    assigned_external_dependencies,
    detailed_source_candidates,
    installed_package_sources,
    official_aliases as validate_official_aliases,
    official_package_routes,
    repository_label_aliases,
)
from repository_manager import RepositoryError, RepositoryRecord, source_uri_matches
from zypper_transaction import (
    PackageRequest,
    TransactionError,
    install_transaction,
    preview_transaction,
)


@dataclass(frozen=True)
class PackageModuleResult:
    exit_code: int
    messages: tuple[str, ...]
    requests: tuple[PackageRequest, ...] = ()
    installed: tuple[str, ...] = ()
    unresolved: tuple[str, ...] = ()


def _with_heartbeat(message: str, operation: Callable[[], object],
                    progress: Callable[[str], None]):
    """Keep a terminal user informed during a slow libzypp query or solve."""
    finished = threading.Event()

    def pulse():
        while not finished.wait(15):
            progress(message)

    worker = threading.Thread(target=pulse, daemon=True)
    worker.start()
    try:
        return operation()
    finally:
        finished.set()


def run_package_module(
    manifest,
    sources: tuple,
    profiles: set[str],
    conditions: dict[str, bool | None],
    records: tuple[RepositoryRecord, ...],
    trusted_external_aliases: set[str],
    query: Callable[[str], RpmInventory],
    *,
    terminal: bool,
    run: Callable,
    zypper: str | None = None,
    sudo: str | None = None,
    progress: Callable[[str], None] = lambda message: print(message, flush=True),
) -> PackageModuleResult:
    """Run a complete package reconciliation after prerequisite modules pass."""
    if manifest.status != "ready" or manifest.unresolved:
        return PackageModuleResult(3, ("Package manifest is still draft or has unresolved requirements.",))
    if not terminal:
        return PackageModuleResult(3, ("Package resolution requires an interactive terminal.",))
    try:
        progress("Reading installed RPM state and checking approved repositories…")
        official = validate_official_aliases(records)
        aliases = repository_label_aliases(records)
        active_profiles = profiles | {"base"}
        installed_details = _with_heartbeat(
            "Still checking installed detailed RPMs…",
            lambda: {
                item.name for item in manifest.packages
                if set(item.profiles) & active_profiles and query(item.name).state == "installed"
            }, progress,
        )
        source_map = {item.name: item for item in sources}
        record_map = {item.alias: item for item in records}
        for alias in trusted_external_aliases:
            source = source_map.get(alias)
            record = record_map.get(alias)
            if (source is None or record is None or not record.enabled or
                    not record.gpg_checked or
                    not source_uri_matches(source.base_url, record.uri)):
                raise RepositoryError(f"Verified external source is missing or has changed: {alias}.")
        progress("Resolving Dux package candidates; no packages will change during this step…")
        candidates = _with_heartbeat(
            "Still resolving Dux providers; no packages have changed…",
            lambda: detailed_source_candidates(
                manifest, profiles, official, trusted_external_aliases,
                run=run, zypper=zypper, installed_names=installed_details,
            ), progress,
        )
        plan = _with_heartbeat(
            "Still reconciling the package list…",
            lambda: reconcile_package_set(manifest, profiles, query, candidates, conditions),
            progress,
        )
    except (PlanError, ResolutionError, RepositoryError, ValueError) as exc:
        return PackageModuleResult(3, (str(exc),))

    messages: list[str] = []
    if plan.official.unknown:
        messages.append("Installed RPM state is unknown: " + ", ".join(plan.official.unknown))
    if plan.detailed.blocked:
        messages.extend(f"Required RPM blocked: {name}: {detail}" for name, detail in plan.detailed.blocked)
    if messages:
        return PackageModuleResult(3, tuple(messages))

    external_assignments = assigned_external_dependencies(sources)
    allowed_external = set(trusted_external_aliases)
    progress("Finding exact providers for missing Tumbleweed packages…")
    ordinary_routes, ordinary_missing = _with_heartbeat(
        "Still looking up exact Tumbleweed providers…",
        lambda: official_package_routes(
            set(plan.official.missing), official, run=run, zypper=zypper,
            repository_aliases=aliases,
        ), progress,
    )
    messages.extend(f"Required official RPM unresolved: {name}: {detail}"
                    for name, detail in ordinary_missing.items())

    installed_names = set(plan.official.present_unverified)
    installed_names.update(name for name, _source in plan.detailed.present_unverified)
    try:
        installed_sources = installed_package_sources(
            installed_names, repository_aliases=aliases, run=run, zypper=zypper,
        )
    except ResolutionError as exc:
        return PackageModuleResult(3, (str(exc),))
    bad_present = []
    notices = []
    for name in plan.official.present_unverified:
        if installed_sources.get(name) not in official:
            inventory = query(name)
            vendors = {item.vendor.casefold() for item in inventory.packages}
            if vendors == {"opensuse"}:
                notices.append(f"Keeping existing openSUSE-vendored RPM: {name}.")
            else:
                bad_present.append(f"{name} is not provided by an approved Tumbleweed repository.")
    for name, selected_source in plan.detailed.present_unverified:
        manifest_entry = next(item for item in manifest.packages if item.name == name)
        acceptable = set()
        for source_name in manifest_entry.source_order:
            if source_name == "tumbleweed":
                acceptable.update(official)
            elif source_name in trusted_external_aliases:
                acceptable.add(source_name)
        if installed_sources.get(name) not in acceptable:
            inventory = query(name)
            vendors = {item.vendor.casefold() for item in inventory.packages}
            if ("tumbleweed" in manifest_entry.source_order and vendors == {"opensuse"}):
                notices.append(f"Keeping existing openSUSE-vendored RPM: {name}.")
            else:
                bad_present.append(f"{name} is installed from {installed_sources.get(name) or 'an unknown source'}, outside its approved source order.")
    if bad_present:
        messages.extend(bad_present)
    if messages:
        return PackageModuleResult(3, tuple(messages))
    messages.extend(notices)

    requests: list[PackageRequest] = [PackageRequest(name, None)
                                      for name in plan.official.missing
                                      if name in ordinary_routes]
    detailed_by_name = {item.name: item for item in manifest.packages}
    required_detail = []
    optional_detail = []
    for name, source in plan.detailed.install:
        request = PackageRequest(name, source)
        (required_detail if detailed_by_name[name].required else optional_detail).append(request)
    requests.extend(required_detail)
    # An external route can only be used if the repositories module proved it
    # active and GPG-checked during this invocation.
    if any(item.repository is not None and item.repository not in allowed_external
           for item in requests):
        return PackageModuleResult(3, ("A selected external package source is not verified and ready.",),
                                   tuple(requests))

    pending = plan.pending_artifacts
    if plan.detailed.deferred:
        messages.extend(f"Optional package deferred: {name}: {detail}"
                        for name, detail in plan.detailed.deferred)
    if pending:
        messages.extend(f"Required direct artifact remains open: {name}" for name in pending)
    if not requests:
        return PackageModuleResult(7 if pending else 0, tuple(messages), (), (), pending)

    approved_repositories = set(official) | allowed_external
    # Probe optional RPMs alone first. An optional source/dependency failure
    # must not make the required desktop transaction fail (for example Brave
    # may independently pull an unassigned keyring helper).
    accepted_optional: list[PackageRequest] = []
    for optional in optional_detail:
        try:
            optional_plan = preview_transaction(
                (optional,), approved_repositories, set(official), external_assignments,
                repository_aliases=aliases, run=run, zypper=zypper, sudo=sudo,
            )
        except TransactionError as exc:
            messages.append(f"Optional package deferred: {optional.name}: {exc}")
            continue
        if optional_plan.blocked:
            messages.extend(f"Optional package deferred: {optional.name}: {item}"
                            for item in optional_plan.blocked)
            continue
        accepted_optional.append(optional)
    requests.extend(accepted_optional)

    progress("Preparing the combined Zypper dry run; dependency solving can take a few minutes…")
    try:
        preview = _with_heartbeat(
            "Zypper is still solving the combined install plan…",
            lambda: preview_transaction(
                tuple(requests), approved_repositories, set(official), external_assignments,
                repository_aliases=aliases, run=run, zypper=zypper, sudo=sudo,
            ), progress,
        )
    except TransactionError as exc:
        return PackageModuleResult(3, (*messages, f"Zypper package plan failed: {exc}"), tuple(requests))
    if preview.blocked:
        if accepted_optional:
            required_requests = requests[:-len(accepted_optional)]
            try:
                required_preview = preview_transaction(
                    tuple(required_requests), approved_repositories, set(official), external_assignments,
                    repository_aliases=aliases, run=run, zypper=zypper, sudo=sudo,
                )
            except TransactionError as exc:
                return PackageModuleResult(3, (*messages, f"Zypper package plan failed: {exc}"),
                                           tuple(required_requests))
            if not required_preview.blocked:
                messages.extend(f"Optional package deferred: {item.name}: combined plan conflicts with the required package set."
                                for item in accepted_optional)
                requests = required_requests
                preview = required_preview
            else:
                messages.extend(f"Blocked package plan: {item}" for item in required_preview.blocked)
                return PackageModuleResult(3, tuple(messages), tuple(required_requests))
        else:
            messages.extend(f"Blocked package plan: {item}" for item in preview.blocked)
            return PackageModuleResult(3, tuple(messages), tuple(requests))
    messages.extend(
        f"Planned: {rpm.name} {rpm.version} {rpm.architecture} from {rpm.repository}"
        for rpm in preview.install
    )
    progress("Review the Zypper plan below. No installation starts until you confirm it.")

    def installed(name: str) -> bool | None:
        state = query(name).state
        return True if state == "installed" else False if state == "absent" else None

    progress("Starting the confirmed Zypper transaction…")
    try:
        result = install_transaction(
            tuple(requests), approved_repositories, set(official), installed=installed,
            terminal=terminal, run=run, zypper=zypper, sudo=sudo,
        )
    except TransactionError as exc:
        return PackageModuleResult(3, (*messages, str(exc)), tuple(requests))
    messages.extend(f"Verified installed: {name}" for name in result.verified)
    messages.extend(f"Not verified after transaction: {name}" for name in result.unresolved)
    if pending and result.exit_code == 0:
        result_code = 7
    else:
        result_code = result.exit_code
    return PackageModuleResult(result_code, tuple(messages), tuple(requests),
                               result.verified, tuple((*result.unresolved, *pending)))
