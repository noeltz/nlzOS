"""Conservative building blocks for discovering storage backing paths.

These helpers do not establish all persistent swap configuration or the entire
baseline. In particular, active swap is not a complete inventory of configured
but inactive swap. Do not treat their output alone as preflight approval.
"""

from dataclasses import dataclass
from pathlib import Path
import json
import os
import re
import stat
from uuid import UUID
from typing import Callable


_SWAP_ESCAPES = {"040": " ", "011": "\t", "012": "\n", "134": "\\"}


def parse_active_swap(data: str) -> list[tuple[str, str]] | None:
    """Parse /proc/swaps paths and types; an empty active list is valid."""
    lines = data.splitlines()
    if not lines or lines[0].split() != ["Filename", "Type", "Size", "Used", "Priority"]:
        return None
    result = []
    for line in lines[1:]:
        fields = line.split()
        if len(fields) != 5 or fields[1] not in ("partition", "file"):
            return None
        raw = fields[0]
        valid = True
        def unescape(match: re.Match[str]) -> str:
            nonlocal valid
            value = _SWAP_ESCAPES.get(match.group(1))
            if value is None:
                valid = False
                return ""
            return value
        if re.search(r"\\(?!\d{3})", raw):
            return None
        path = re.sub(r"\\(\d{3})", unescape, raw)
        if not valid or not path.startswith("/"):
            return None
        result.append((path, fields[1]))
    return result


def single_btrfs_member(fsid: str, *, sysfs: Path = Path("/sys/fs/btrfs")) -> str | None:
    """Return a single healthy member's /dev path, otherwise unknown.

    The kernel exposes member links under devices/ and state under devinfo/.
    Missing devices, replacement, multi-device or unrecognized kernel layouts are
    deliberately not accepted by this limited discovery path.
    """
    try:
        canonical = str(UUID(fsid))
        if canonical != fsid.lower():
            return None
        root = sysfs / canonical
        devices = list((root / "devices").iterdir())
        devinfo = list((root / "devinfo").iterdir())
        if len(devices) != 1 or len(devinfo) != 1:
            return None
        device, info = devices[0], devinfo[0]
        if not device.is_symlink() or not re.fullmatch(r"[A-Za-z0-9_.+!-]+", device.name):
            return None
        if not info.is_dir() or not info.name.isdigit():
            return None
        if any((info / key).read_text().strip() != expected for key, expected in (
            ("missing", "0"), ("in_fs_metadata", "1"), ("replace_target", "0"),
        )):
            return None
        return f"/dev/{device.name}"
    except (OSError, ValueError, TypeError):
        return None


def parse_fstab_swap(data: str) -> list[str] | None:
    """Read swap sources from findmnt JSON without resolving UUIDs or units.

    This does not include standalone systemd swap units or validate whether
    the named device is encrypted; callers must account for both separately.
    """
    try:
        filesystems = json.loads(data)["filesystems"]
        if not isinstance(filesystems, list):
            return None
        sources = []
        for entry in filesystems:
            if not isinstance(entry, dict) or not isinstance(entry.get("fstype"), str):
                return None
            if entry["fstype"] != "swap":
                continue
            source = entry.get("source")
            if not isinstance(source, str) or not source:
                return None
            sources.append(source)
        return sources
    except (ValueError, TypeError, KeyError):
        return None


@dataclass(frozen=True)
class MountSource:
    target: str
    source: str
    fstype: str
    uuid: str | None


def parse_mount_source(data: str, requested: str) -> MountSource | None:
    """Parse one findmnt result for the filesystem containing requested."""
    try:
        filesystems = json.loads(data)["filesystems"]
        if not isinstance(filesystems, list) or len(filesystems) != 1:
            return None
        entry = filesystems[0]
        if not isinstance(entry, dict) or not requested.startswith("/"):
            return None
        target, source, fstype = (entry.get(key) for key in ("target", "source", "fstype"))
        fsid = entry.get("uuid")
        if (not isinstance(target, str) or not target.startswith("/") or
            not isinstance(source, str) or not source.startswith("/dev/") or
            not isinstance(fstype, str) or not fstype or
            (fsid is not None and not isinstance(fsid, str))):
            return None
        prefix = target.rstrip("/") + "/"
        if requested != target and not requested.startswith(prefix):
            return None
        return MountSource(target, source, fstype, fsid)
    except (ValueError, TypeError, KeyError):
        return None


def mount_backing_device(mount: MountSource, *, sysfs: Path = Path("/sys/fs/btrfs")) -> str | None:
    """Identify one backing block path; ambiguous Btrfs membership stays unknown."""
    match = re.fullmatch(r"(/dev/[^\[\]]+)(?:\[[^\[\]]*\])?", mount.source)
    if not match:
        return None
    source = os.path.realpath(match.group(1))
    if mount.fstype != "btrfs":
        return source
    if not mount.uuid:
        return None
    member = single_btrfs_member(mount.uuid, sysfs=sysfs)
    if member is None or os.path.realpath(member) != source:
        return None
    return source


@dataclass(frozen=True)
class StorageEvidence:
    """Unverified current-namespace facts; this is not storage approval."""
    root_backing: str | None
    home_backing: str | None
    active_swap: list[tuple[str, str]] | None
    fstab_swap: list[str] | None
    swap_units: list[str] | None
    swap_unit_sources: dict[str, str] | None = None
    resolved_swap_devices: dict[str, str] | None = None


def parse_swap_units(data: str) -> list[str] | None:
    """Parse unit names from systemctl's no-legend unit-file listing."""
    units = []
    for line in data.splitlines():
        fields = line.split()
        if not fields:
            continue
        if len(fields) not in (2, 3) or not fields[0].endswith(".swap"):
            return None
        if fields[0] in units:
            return None
        units.append(fields[0])
    return units


def parse_swap_unit_properties(data: str, units: list[str]) -> dict[str, str] | None:
    """Read each unit's resolved What and load state; reject ambiguity."""
    if not units:
        return {} if not data.strip() else None
    found = {}
    for block in re.split(r"\n\s*\n", data.strip()):
        fields = {}
        for line in block.splitlines():
            key, separator, value = line.partition("=")
            if not separator or key in fields or key not in {"Id", "LoadState", "What"}:
                return None
            fields[key] = value
        name, source = fields.get("Id"), fields.get("What")
        if (name not in units or name in found or fields.get("LoadState") != "loaded" or
            not source or not (source.startswith("/") or re.match(r"^(?:UUID|LABEL|PARTUUID|PARTLABEL)=.+$", source))):
            return None
        found[name] = source
    return found if set(found) == set(units) else None


def collect_storage(
    runner: Callable, *, sysfs: Path = Path("/sys/fs/btrfs"),
    swaps_path: Path = Path("/proc/swaps"), inspect_systemd: bool = False,
    stat_path: Callable = os.stat,
) -> StorageEvidence:
    """Gather partial storage evidence with fixed read-only commands only."""
    def mount_device(path: str) -> str | None:
        result = runner(("findmnt", "--json", "--target", path, "--output", "TARGET,SOURCE,FSTYPE,UUID"))
        if result is None or result.returncode != 0:
            return None
        mount = parse_mount_source(result.stdout, path)
        return mount_backing_device(mount, sysfs=sysfs) if mount else None

    try:
        active = parse_active_swap(swaps_path.read_text())
    except (OSError, UnicodeError):
        active = None
    fstab_result = runner(("findmnt", "--fstab", "--json", "--output", "SOURCE,FSTYPE"))
    fstab = parse_fstab_swap(fstab_result.stdout) if fstab_result and fstab_result.returncode == 0 else None
    units = None
    if inspect_systemd:
        unit_result = runner(("systemctl", "list-unit-files", "--type=swap", "--no-legend", "--no-pager"))
        if unit_result and unit_result.returncode == 0:
            units = parse_swap_units(unit_result.stdout)
    unit_sources = None
    if units == []:
        unit_sources = {}
    elif units is not None and len(units) <= 256:
        # What is a native property of org.freedesktop.systemd1.Swap.
        result = runner(("systemctl", "show", "--all", "--property=Id", "--property=LoadState",
                         "--property=What", "--", *units))
        if result and result.returncode == 0:
            unit_sources = parse_swap_unit_properties(result.stdout, units)
    resolved = None
    if active is not None and fstab is not None and unit_sources is not None:
        specs = {path for path, _ in active} | set(fstab) | set(unit_sources.values())
        resolved = {}
        for spec in sorted(specs):
            device = resolve_swap_spec(spec, runner, sysfs=sysfs, stat_path=stat_path)
            if device is None:
                resolved = None
                break
            resolved[spec] = device
    return StorageEvidence(mount_device("/"), mount_device("/home"), active, fstab, units, unit_sources, resolved)


def resolve_swap_spec(
    spec: str, runner: Callable, *, sysfs: Path = Path("/sys/fs/btrfs"),
    stat_path: Callable = os.stat,
) -> str | None:
    """Resolve one swap device or file to its backing device, or unknown.

    Tag resolution must yield exactly one device. A swap file's containing
    mount is resolved separately, including the restricted Btrfs member check.
    The caller must still inventory all configured units and classify ancestry.
    """
    if re.fullmatch(r"(?:UUID|LABEL|PARTUUID|PARTLABEL)=.+", spec):
        result = runner(("blkid", "--output", "device", "--match-token", spec))
        if result is None or result.returncode != 0:
            return None
        devices = result.stdout.splitlines()
        if len(devices) != 1 or not devices[0].startswith("/dev/"):
            return None
        path = devices[0]
    elif spec.startswith("/"):
        path = spec
    else:
        return None
    try:
        info = stat_path(path)
    except (OSError, ValueError):
        return None
    if stat.S_ISBLK(info.st_mode):
        return os.path.realpath(path)
    if not stat.S_ISREG(info.st_mode):
        return None
    mount_result = runner(("findmnt", "--json", "--target", path, "--output", "TARGET,SOURCE,FSTYPE,UUID"))
    if mount_result is None or mount_result.returncode != 0:
        return None
    mount = parse_mount_source(mount_result.stdout, path)
    return mount_backing_device(mount, sysfs=sysfs) if mount else None
