"""Conservative block-device ancestry checks for future preflight collection.

The caller must resolve every root, home and persistent swap backing device;
this module cannot discover Btrfs multi-device membership or swap files itself.
Unsupported or incomplete ancestry is unknown, never implicitly unencrypted.
"""

import json


_SUPPORTED_TYPES = frozenset({"disk", "part"})


def unencrypted_ancestry(lsblk_output: str, required_devices: list[str]) -> bool | None:
    """Check all required device chains, returning True, False, or unknown.

    Input is JSON from `lsblk --json --tree --paths --output PATH,TYPE,FSTYPE`.
    Only directly represented disk/partition trees can establish a positive
    result. Encrypted nodes always return False; device-mapper, RAID and other
    topologies require additional evidence and return unknown.
    """
    try:
        roots = json.loads(lsblk_output)["blockdevices"]
    except (ValueError, TypeError, KeyError):
        return None
    if not isinstance(roots, list) or not required_devices:
        return None
    paths: dict[str, list[tuple[bool, bool]]] = {}

    def visit(node: object, encrypted: bool, supported: bool) -> bool:
        if not isinstance(node, dict):
            return False
        path, kind = node.get("path"), node.get("type")
        fstype, children = node.get("fstype"), node.get("children", [])
        if not isinstance(path, str) or not path.startswith("/dev/") or not isinstance(kind, str):
            return False
        if fstype is not None and not isinstance(fstype, str):
            return False
        if not isinstance(children, list):
            return False
        encrypted = encrypted or kind == "crypt" or fstype == "crypto_LUKS"
        supported = supported and kind in _SUPPORTED_TYPES
        paths.setdefault(path, []).append((encrypted, supported))
        return all(visit(child, encrypted, supported) for child in children)

    for root in roots:
        # A partition without its disk parent is incomplete ancestry.
        rooted_at_disk = isinstance(root, dict) and root.get("type") == "disk"
        if not visit(root, False, rooted_at_disk):
            return None
    selected = []
    for device in required_devices:
        if not isinstance(device, str) or device not in paths:
            return None
        selected.extend(paths[device])
    if any(encrypted for encrypted, _ in selected):
        return False
    if any(not supported for _, supported in selected):
        return None
    return True


def classify_storage(evidence: object, runner) -> bool | None:
    """Classify only after every swap source and both mounts were resolved."""
    root = getattr(evidence, "root_backing", None)
    home = getattr(evidence, "home_backing", None)
    swaps = getattr(evidence, "resolved_swap_devices", None)
    if not root or not home or not isinstance(swaps, dict):
        return None
    result = runner(("lsblk", "--json", "--tree", "--paths", "--output", "PATH,TYPE,FSTYPE"))
    if result is None or result.returncode != 0:
        return None
    return unencrypted_ancestry(result.stdout, [root, home, *swaps.values()])
