"""Plan and install exactly the packages listed for selected profiles."""

from dataclasses import dataclass
from typing import Callable

from package_inventory import RpmInventory
from package_manifest import PackageManifest, selected_packages
from package_resolver import (
    profile_repository_aliases,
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


def run_package_module(
    manifest: PackageManifest,
    sources: tuple,
    profiles: set[str],
    records: tuple[RepositoryRecord, ...],
    selected_external_repositories: set[str],
    query: Callable[[str], RpmInventory],
    *,
    terminal: bool,
    run: Callable,
    zypper: str | None = None,
    sudo: str | None = None,
    progress: Callable[[str], None] = lambda message: print(message, flush=True),
) -> PackageModuleResult:
    """Use profile lists as desired state and let Zypper solve dependencies."""
    if not terminal:
        return PackageModuleResult(3, ("Package resolution requires an interactive terminal.",))
    try:
        listed = selected_packages(manifest, profiles)
        official = tuple(record.alias for record in records
                         if record.alias.startswith("download.opensuse.org-") and
                         record.enabled and record.gpg_checked)
        if not official:
            raise RepositoryError("No enabled GPG-checked official Tumbleweed repositories are available.")
        aliases = repository_label_aliases(records)
        source_map = {source.name: source for source in sources}
        record_map = {record.alias: record for record in records}
        used_external = profile_repository_aliases(listed, official, selected_external_repositories)
        if used_external != selected_external_repositories:
            missing = sorted(used_external - selected_external_repositories)
            raise RepositoryError("Selected profile repositories were not refreshed: " + ", ".join(missing))
        for alias in used_external:
            source, record = source_map.get(alias), record_map.get(alias)
            if (source is None or record is None or not record.enabled or not record.gpg_checked or
                    not source_uri_matches(source.base_url, record.uri)):
                raise RepositoryError(f"Approved repository is unavailable, changed, or has GPG checks off: {alias}.")

        progress("Checking listed package inventory…")
        inventory = {name: query(name).state for name, _source in listed}
        unknown = sorted(name for name, state in inventory.items()
                         if state not in ("installed", "absent"))
        if unknown:
            return PackageModuleResult(3, ("Installed RPM state is unknown: " + ", ".join(unknown),))
        requests = tuple(PackageRequest(name, None if source == "tumbleweed" else source)
                         for name, source in listed if inventory[name] == "absent")
        approved = set(official) | used_external
        if not requests:
            return PackageModuleResult(0, ("All listed packages are already installed.",))

        progress("Preparing the Zypper plan for listed packages and their dependencies…")
        preview = preview_transaction(
            requests, approved, set(official), repository_aliases=aliases,
            dependency_repositories=used_external, run=run, zypper=zypper, sudo=sudo,
        )
        if preview.blocked:
            return PackageModuleResult(3, tuple(f"Package plan blocked: {finding}" for finding in preview.blocked),
                                       requests)
        listed_names = {request.name for request in requests}
        planned_names = {rpm.name for rpm in preview.install}
        missing_listed = sorted(listed_names - planned_names)
        if missing_listed:
            return PackageModuleResult(3, ("Listed packages missing from Zypper plan: " +
                                           ", ".join(missing_listed),), requests)
        messages = tuple(f"Planned: {rpm.name} {rpm.version} {rpm.architecture} from {rpm.repository}"
                         for rpm in preview.install)
        progress("Review the Zypper plan. No installation starts until you confirm it.")

        def installed(name: str) -> bool | None:
            state = query(name).state
            return True if state == "installed" else False if state == "absent" else None

        transaction = install_transaction(requests, approved, set(official), installed=installed,
                                          terminal=terminal, run=run, zypper=zypper, sudo=sudo)
        return PackageModuleResult(transaction.exit_code, messages, requests,
                                   transaction.verified, transaction.unresolved)
    except (RepositoryError, TransactionError, OSError, ValueError) as exc:
        return PackageModuleResult(3, (str(exc),))