"""Prepare Niri user-service links before the first graphical login.

This is an installation building block. The caller must verify package ownership,
the target user, backup policy and search indexing behavior before applying it.
"""

from dataclasses import dataclass
from pathlib import Path
import os


class SessionLinkError(RuntimeError):
    pass


@dataclass(frozen=True)
class SessionLinkPlan:
    wants_dir: Path
    links: tuple[tuple[Path, Path], ...]


def plan_session_links(config_home: Path, unit_dir: Path, *, search_filename_only: bool) -> SessionLinkPlan:
    """Plan only packaged DMS and verified filename-only Search service links."""
    if not config_home.is_absolute() or not unit_dir.is_absolute():
        raise SessionLinkError("Config and packaged unit paths must be absolute.")
    if type(search_filename_only) is not bool:
        raise SessionLinkError("Search indexing verification must be explicit.")
    wants = config_home / "systemd/user/niri.service.wants"
    names = ("dms.service", "dsearch.service") if search_filename_only else ("dms.service",)
    links = []
    for name in names:
        unit = unit_dir / name
        if not unit.is_file():
            raise SessionLinkError(f"Packaged user unit is missing: {unit}.")
        links.append((wants / name, unit))
    return SessionLinkPlan(wants, tuple(links))


def apply_session_links(plan: SessionLinkPlan) -> None:
    """Create missing links, preserve matching ones, and stop on a conflict."""
    # Preflight all targets before creating any link. Conflicting existing files
    # need the installer's documented backup path; never replace them here.
    for link, target in plan.links:
        if link.parent != plan.wants_dir or link.name not in ("dms.service", "dsearch.service"):
            raise SessionLinkError("Invalid session link plan.")
        if not target.is_absolute() or not target.is_file():
            raise SessionLinkError(f"Packaged user unit is unavailable: {target}.")
        if os.path.lexists(link):
            if not link.is_symlink() or os.readlink(link) != str(target):
                raise SessionLinkError(f"Existing session link needs conflict handling: {link}.")
    try:
        plan.wants_dir.mkdir(parents=True, exist_ok=True)
        if plan.wants_dir.is_symlink() or not plan.wants_dir.is_dir():
            raise SessionLinkError(f"Invalid Niri wants directory: {plan.wants_dir}.")
        for link, target in plan.links:
            if not os.path.lexists(link):
                link.symlink_to(target)
    except OSError as exc:
        raise SessionLinkError(f"Could not prepare Niri session services: {exc}") from exc
