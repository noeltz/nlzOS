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


def plan_session_links(config_home: Path, dms_unit_dir: Path, dsearch_unit: Path | None = None, *, search_filename_only: bool) -> SessionLinkPlan:
    """Plan the packaged DMS and project-managed filename-only Search service links."""
    if dsearch_unit is None:
        dsearch_unit = dms_unit_dir / "dsearch.service"
    if not config_home.is_absolute() or not dms_unit_dir.is_absolute() or not dsearch_unit.is_absolute():
        raise SessionLinkError("Config and user service paths must be absolute.")
    if type(search_filename_only) is not bool:
        raise SessionLinkError("Search indexing verification must be explicit.")
    wants = config_home / "systemd/user/niri.service.wants"
    dms_unit = dms_unit_dir / "dms.service"
    if not dms_unit.is_file():
        raise SessionLinkError(f"Packaged DMS user unit is missing: {dms_unit}.")
    links = [(wants / "dms.service", dms_unit)]
    if search_filename_only:
        if dsearch_unit.name != "dsearch.service" or not dsearch_unit.is_file():
            raise SessionLinkError(f"Project-managed Dux Search user unit is missing: {dsearch_unit}.")
        links.append((wants / "dsearch.service", dsearch_unit))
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
