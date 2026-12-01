"""Read package lists grouped by profile and approved repository."""

from dataclasses import dataclass
from pathlib import Path
import re
import tomllib


PROFILES = frozenset({"base", "development", "gaming", "virtualization"})
PACKAGE = re.compile(r"[A-Za-z0-9][A-Za-z0-9+_.-]*\Z")
SOURCE = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*\Z")


class ManifestError(ValueError):
    pass


@dataclass(frozen=True)
class PackageManifest:
    profiles: dict[str, dict[str, tuple[str, ...]]]


def inspect_manifest(path: Path, sources: tuple) -> PackageManifest:
    """Validate package lists and ensure every repository group is allowlisted."""
    try:
        with path.open("rb") as stream:
            data = tomllib.load(stream)
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise ManifestError(f"Cannot read package manifest: {exc}") from exc

    if set(data) != {"profiles"} or not isinstance(data["profiles"], dict):
        raise ManifestError("Package manifest must contain only a profiles table.")
    if set(data["profiles"]) != PROFILES:
        raise ManifestError("Package profiles are incomplete or unknown.")

    approved_sources = {item.name for item in sources}
    profiles: dict[str, dict[str, tuple[str, ...]]] = {}
    owners: dict[str, tuple[str, str]] = {}
    for profile_name, groups in data["profiles"].items():
        if not isinstance(groups, dict) or not groups:
            raise ManifestError(f"Profile must contain package lists: {profile_name}.")
        parsed: dict[str, tuple[str, ...]] = {}
        for repository, names in groups.items():
            if repository != "rpm" and (not isinstance(repository, str) or
                                          not SOURCE.fullmatch(repository) or
                                          repository not in approved_sources):
                raise ManifestError(f"Package list uses an unapproved repository: {repository}.")
            if (not isinstance(names, list) or
                    any(not isinstance(name, str) or not PACKAGE.fullmatch(name) for name in names) or
                    len(names) != len(set(names))):
                raise ManifestError(f"Invalid or duplicate package in {profile_name}.{repository}.")
            for name in names:
                if name in owners:
                    previous_profile, previous_source = owners[name]
                    raise ManifestError(
                        f"Package {name} is listed more than once ({previous_profile}.{previous_source}, "
                        f"{profile_name}.{repository}).")
                owners[name] = (profile_name, repository)
            parsed[repository] = tuple(names)
        profiles[profile_name] = parsed
    return PackageManifest(profiles)


def selected_packages(manifest: PackageManifest, profiles: set[str]) -> tuple[tuple[str, str], ...]:
    """Return unique `(package, source)` requests from Base and selected profiles."""
    if not profiles.issubset(PROFILES):
        raise ManifestError("Unknown package profile.")
    selected = profiles | {"base"}
    result: list[tuple[str, str]] = []
    for profile in ("base", *sorted(selected - {"base"})):
        for source, names in manifest.profiles[profile].items():
            route = "tumbleweed" if source == "rpm" else source
            result.extend((name, route) for name in names)
    return tuple(result)


def external_repositories(requests: tuple[tuple[str, str], ...]) -> set[str]:
    """Return the external repositories required by the selected requests."""
    return {source for _name, source in requests if source != "tumbleweed"}
