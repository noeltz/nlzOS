"""Collect a limited, read-only subset of host evidence for future preflight.

These checks alone do not establish the INST-01 baseline: storage ancestry,
snapshot integration, authorization, network and source checks are separate.
Unknown results must never be converted into a successful prerequisite check.
"""

from dataclasses import dataclass
import json
import os
import platform
import re
import subprocess
from typing import Callable


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str


Runner = Callable[[tuple[str, ...]], CommandResult | None]


@dataclass(frozen=True)
class BasicEvidence:
    architecture: str
    container: bool | None
    uefi: bool | None
    active_bootloader: str | None
    secure_boot: bool | None
    root_btrfs: bool | None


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


def parse_bootctl_status(output: str) -> tuple[str | None, bool | None]:
    """Read only the *current* boot loader and Secure Boot from bootctl output."""
    current_section = False
    products = []
    secure_values = []
    for line in output.splitlines():
        if line and not line[0].isspace():
            current_section = line.strip() == "Current Boot Loader:"
        if current_section:
            match = re.fullmatch(r"\s*Product:\s*(\S+)(?:\s+.*)?", line)
            if match:
                products.append(match.group(1))
        match = re.fullmatch(r"\s*Secure Boot:\s*(enabled|disabled)(?:\s+.*)?", line)
        if match:
            secure_values.append(match.group(1) == "enabled")
    loader = products[0] if len(products) == 1 else None
    secure = secure_values[0] if len(secure_values) == 1 else None
    return loader, secure


def parse_root_filesystem(output: str) -> bool | None:
    """Read a single exact root mount's filesystem type from findmnt JSON."""
    try:
        data = json.loads(output)
        filesystems = data["filesystems"]
        if not isinstance(filesystems, list) or len(filesystems) != 1:
            return None
        root = filesystems[0]
        if not isinstance(root, dict) or root.get("target") != "/":
            return None
        fstype = root.get("fstype")
        if not isinstance(fstype, str) or not fstype:
            return None
        return fstype == "btrfs"
    except (ValueError, KeyError, TypeError):
        return None


def collect_basic(
    *, runner: Runner = run_read_only,
    architecture: str | None = None,
    efi_directory: Callable[[], bool] | None = None,
) -> BasicEvidence:
    """Collect facts without sudo, writes, or a claim of complete preflight."""
    if efi_directory is None:
        efi_directory = lambda: os.path.isdir("/sys/firmware/efi")
    container_result = runner(("systemd-detect-virt", "--container", "--quiet"))
    if container_result is None or container_result.returncode not in (0, 1):
        container = None
    else:
        container = container_result.returncode == 0

    # A container can expose host paths while concealing the booted host state.
    uefi = efi_directory() if container is False else None
    boot = runner(("bootctl", "--no-pager", "status")) if container is False else None
    loader, secure = parse_bootctl_status(boot.stdout) if boot and boot.returncode == 0 else (None, None)
    mount = runner(("findmnt", "--json", "--target", "/", "--output", "TARGET,FSTYPE"))
    root_btrfs = parse_root_filesystem(mount.stdout) if mount and mount.returncode == 0 else None
    return BasicEvidence(
        architecture=architecture if architecture is not None else platform.machine(),
        container=container,
        uefi=uefi,
        active_bootloader=loader,
        secure_boot=secure,
        root_btrfs=root_btrfs,
    )
