"""Evaluate independently collected INST-01 baseline evidence.

Collection of host evidence and the installer entry point are separate work.
Unknown required evidence fails closed. Secure Boot is recorded but optional.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class BaselineEvidence:
    architecture: str | None
    uefi: bool | None
    active_bootloader: str | None
    root_btrfs: bool | None
    native_snapshot_integration: bool | None
    storage_unencrypted: bool | None
    secure_boot: bool | None


@dataclass(frozen=True)
class BaselineIssue:
    feature: str
    actual: object
    expected: object


def snapshot_integration(evidence: object) -> bool | None:
    """Combine the observed native snapshot prerequisites without hiding unknowns."""
    values = tuple(getattr(evidence, field, None) for field in (
        "snapshot_layout", "root_is_default", "snapper_root", "snapper_active",
        "current_entry_matches", "zypp_plugin_installed", "sdboot_plugin_installed",
    ))
    if any(value is False for value in values):
        return False
    if all(value is True for value in values):
        return True
    return None


def evaluate_baseline(evidence: BaselineEvidence) -> list[BaselineIssue]:
    """Return unmet required facts; do not alter the system or firmware."""
    checks = (
        ("architecture", evidence.architecture, "x86_64"),
        ("UEFI boot", evidence.uefi, True),
        ("active bootloader", evidence.active_bootloader, "systemd-boot"),
        ("Btrfs root", evidence.root_btrfs, True),
        ("native snapshot integration", evidence.native_snapshot_integration, True),
        ("unencrypted system, home and persistent swap", evidence.storage_unencrypted, True),
    )
    return [BaselineIssue(feature, actual, expected)
            for feature, actual, expected in checks
            if type(actual) is not type(expected) or actual != expected]
