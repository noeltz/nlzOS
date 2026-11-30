"""Read-only checks of Btrfs, Snapper and systemd-boot snapshot evidence.

These observations are not a rollback test and do not, by themselves, prove
that a future Zypper transaction will create usable snapshots.
"""

from dataclasses import dataclass
import json
import re
from typing import Callable


@dataclass(frozen=True)
class SnapshotEvidence:
    snapshot_id: int | None
    snapshot_layout: bool | None
    root_is_default: bool | None
    snapper_root: bool | None
    snapper_active: bool | None
    current_entry_matches: bool | None
    zypp_plugin_installed: bool | None
    sdboot_plugin_installed: bool | None


def _mount(output: str, target: str) -> dict | None:
    try:
        mounts = json.loads(output)["filesystems"]
        if not isinstance(mounts, list) or len(mounts) != 1 or not isinstance(mounts[0], dict):
            return None
        mount = mounts[0]
        if mount.get("target") != target or not all(
            isinstance(mount.get(key), str) and mount[key] for key in ("fstype", "fsroot", "uuid")
        ):
            return None
        return mount
    except (ValueError, TypeError, KeyError):
        return None


def snapshot_layout(root_json: str, snapshots_json: str) -> tuple[bool | None, int | None, str | None]:
    """Check the mounted root snapshot against the mounted snapshots subvolume."""
    root, snapshots = _mount(root_json, "/"), _mount(snapshots_json, "/.snapshots")
    if root is None or snapshots is None:
        return None, None, None
    if root["fstype"] != "btrfs" or snapshots["fstype"] != "btrfs" or root["uuid"] != snapshots["uuid"]:
        return False, None, root["fsroot"]
    base = snapshots["fsroot"].rstrip("/")
    if not base or not base.endswith("/.snapshots"):
        return False, None, root["fsroot"]
    match = re.fullmatch(re.escape(base) + r"/([1-9][0-9]*)/snapshot", root["fsroot"])
    if not match:
        return False, None, root["fsroot"]
    return True, int(match.group(1)), root["fsroot"]


def root_is_default(output: str, root_fsroot: str) -> bool | None:
    """Compare btrfs's reported default subvolume path with the running root."""
    match = re.fullmatch(r"ID\s+\d+\s+gen\s+\d+\s+top level\s+\d+\s+path\s+([^\n]+)\s*", output.strip())
    if not match:
        return None
    path = match.group(1).strip()
    if path == "<FS_TREE>":
        path = "/"
    elif not path.startswith("/"):
        path = "/" + path
    return path == root_fsroot


def snapper_root_config(output: str) -> bool | None:
    try:
        configs = json.loads(output)["configs"]
        if not isinstance(configs, list) or any(not isinstance(item, dict) for item in configs):
            return None
        roots = [item for item in configs if item.get("config") == "root"]
        if len(roots) > 1:
            return None
        if not roots:
            return False
        if not isinstance(roots[0].get("subvolume"), str):
            return None
        return roots[0]["subvolume"] == "/"
    except (ValueError, TypeError, KeyError):
        return None


def snapper_active_snapshot(output: str, snapshot: int) -> bool | None:
    try:
        snapshots = json.loads(output)["root"]
        if not isinstance(snapshots, list) or any(not isinstance(item, dict) for item in snapshots):
            return None
        matching = [item for item in snapshots if type(item.get("number")) is int and item["number"] == snapshot]
        if len(matching) != 1 or type(matching[0].get("active")) is not bool:
            return None
        return matching[0]["active"]
    except (ValueError, TypeError, KeyError):
        return None


def current_boot_entry(output: str) -> str | None:
    current_section = False
    entries = []
    for line in output.splitlines():
        if line and not line[0].isspace() and line.strip().endswith(":"):
            current_section = line.strip() == "Current Boot Loader:"
        if current_section:
            match = re.fullmatch(r"\s*Current Entry:\s*(\S+)", line)
            if match:
                entries.append(match.group(1))
    return entries[0] if len(entries) == 1 else None


def entry_in_snapshot_list(output: str, entry: str) -> bool | None:
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    if any(not re.fullmatch(r"[A-Za-z0-9_.+@-]+\.conf", line) for line in lines):
        return None
    return entry in lines


def collect_snapshots(runner: Callable, *, host_confirmed: bool) -> SnapshotEvidence:
    """Collect bounded, unprivileged observations; do not invoke sudo."""
    if not host_confirmed:
        return SnapshotEvidence(None, None, None, None, None, None, None, None)

    def read(*command):
        result = runner(command)
        return result.stdout if result and result.returncode == 0 else None

    def package(name):
        # A nonzero query could also be an RPM database error, so it is unknown.
        return True if read("rpm", "-q", "--quiet", name) is not None else None

    root = read("findmnt", "--json", "--target", "/", "--output", "TARGET,FSTYPE,FSROOT,UUID")
    snapshots = read("findmnt", "--json", "--target", "/.snapshots", "--output", "TARGET,FSTYPE,FSROOT,UUID")
    layout, number, fsroot = snapshot_layout(root, snapshots) if root is not None and snapshots is not None else (None, None, None)
    default_output = read("btrfs", "subvolume", "get-default", "/") if fsroot else None
    default = root_is_default(default_output, fsroot) if default_output is not None else None
    config_output = read("snapper", "--no-dbus", "--jsonout", "list-configs")
    config = snapper_root_config(config_output) if config_output is not None else None
    snapper_output = read("snapper", "--no-dbus", "--jsonout", "-c", "root", "list", "--disable-used-space") if number else None
    active = snapper_active_snapshot(snapper_output, number) if snapper_output is not None else None
    boot_output = read("bootctl", "--no-pager", "status") if number else None
    entry = current_boot_entry(boot_output) if boot_output is not None else None
    entries = read("sdbootutil", "list-entries", str(number)) if number and entry else None
    match = entry_in_snapshot_list(entries, entry) if entries is not None else None
    return SnapshotEvidence(number, layout, default, config, active, match,
                            package("snapper-zypp-plugin"), package("sdbootutil-snapper"))
