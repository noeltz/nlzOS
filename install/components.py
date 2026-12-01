"""Load and select managed user files for the dotfile bootstrap."""

from dataclasses import dataclass
from pathlib import Path, PurePosixPath
import tomllib
from typing import Callable


class ComponentError(ValueError):
    pass


@dataclass(frozen=True)
class ComponentFile:
    target: str
    profile: str
    requires: tuple[str, ...]
    activation: str = "base"

    @property
    def relative_target(self) -> Path:
        return Path(self.target[2:])


@dataclass(frozen=True)
class ComponentManifest:
    status: str
    files: tuple[ComponentFile, ...]
    profiles: frozenset[str]


def _relative_path(value: object) -> bool:
    if not isinstance(value, str) or not value or "\x00" in value:
        return False
    path = PurePosixPath(value)
    return (not path.is_absolute() and bool(path.parts) and str(path) == value and
            all(part not in (".", "..") for part in path.parts))


def load_component_manifest(path: Path, known_packages: set[str], profiles: set[str]) -> ComponentManifest:
    try:
        with path.open("rb") as stream:
            data = tomllib.load(stream)
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise ComponentError(f"Cannot read component manifest: {exc}") from exc
    if (set(data) != {"schema_version", "status", "files"} or type(data["schema_version"]) is not int or
            data["schema_version"] != 2 or data["status"] not in ("draft", "ready") or
            not isinstance(data["files"], list)):
        raise ComponentError("Invalid component manifest schema.")
    files = []
    targets, sources = set(), set()
    for entry in data["files"]:
        required_fields = {"source", "target", "profile", "requires"}
        if (not isinstance(entry, dict) or not required_fields.issubset(entry) or
                set(entry) - required_fields - {"activation"}):
            raise ComponentError("Invalid component file entry.")
        source, target, profile = entry["source"], entry["target"], entry["profile"]
        if not _relative_path(source) or not isinstance(target, str) or not target.startswith("~/") or not _relative_path(target[2:]):
            raise ComponentError("Component source and target paths must be safe relative paths.")
        if source in sources or target in targets:
            raise ComponentError(f"Duplicate component source or target: {target}.")
        if not isinstance(profile, str) or profile not in profiles:
            raise ComponentError(f"Invalid component profile: {target}.")
        requires = entry["requires"]
        if (not isinstance(requires, list) or any(not isinstance(name, str) or name not in known_packages for name in requires)
                or len(set(requires)) != len(requires)):
            raise ComponentError(f"Unknown or duplicate component package requirement: {target}.")
        activation = entry.get("activation", "base")
        if activation not in ("base", "personal"):
            raise ComponentError(f"Invalid component activation: {target}.")
        sources.add(source)
        targets.add(target)
        files.append(ComponentFile(target, profile, tuple(requires), activation))
    return ComponentManifest(data["status"], tuple(files), frozenset(profiles))


def selected_component_files(manifest: ComponentManifest, profiles: set[str], *,
                             include_personal_tools: bool = False) -> tuple[ComponentFile, ...]:
    """Select files independently of the current RPM inventory."""
    if manifest.status != "ready":
        raise ComponentError("Component manifest is incomplete; dotfile application is blocked.")
    if not profiles.issubset(manifest.profiles):
        raise ComponentError("Unknown component profile.")
    active_profiles = profiles | {"base"}
    return tuple(item for item in manifest.files
                 if item.profile in active_profiles
                 and (item.activation != "personal" or include_personal_tools))


def select_component_targets(manifest: ComponentManifest, profiles: set[str], query: Callable,
                             *, include_personal_tools: bool = False) -> tuple[Path, ...]:
    """Return selected targets only after their package prerequisites exist."""
    files = selected_component_files(manifest, profiles, include_personal_tools=include_personal_tools)
    states = {}
    for item in files:
        for name in item.requires:
            if name not in states:
                states[name] = query(name).state
            if states[name] != "installed":
                raise ComponentError(f"Component {item.target} requires installed package {name}; state: {states[name]}.")
    return tuple(item.relative_target for item in files)
