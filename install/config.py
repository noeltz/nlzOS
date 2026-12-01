"""Validate installer input before any changes to the target system.

This module is an implementation building block, not an installer entry point.
It uses only the Python 3.11 standard library.
"""

from dataclasses import dataclass
from pathlib import Path
import pwd
import tomllib


class ConfigError(ValueError):
    """The installer invocation or configuration is invalid (exit code 2)."""


@dataclass(frozen=True)
class InstallConfig:
    user: str
    profiles: frozenset[str] = frozenset()


_ALLOWED_KEYS = frozenset(
    {"schema_version", "user", "profiles"}
)


def load_config(path: Path | None, *, real_uid: int) -> InstallConfig:
    """Validate a config file, or use defaults, for the process's real UID."""
    if real_uid == 0:
        raise ConfigError("Run the installer as a normal user, not root.")
    try:
        login = pwd.getpwuid(real_uid).pw_name
    except KeyError as exc:
        raise ConfigError("The invoking user does not have a local account.") from exc

    if path is None:
        data = {}
    else:
        try:
            with path.open("rb") as stream:
                data = tomllib.load(stream)
        except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
            raise ConfigError(f"Cannot read valid TOML configuration: {exc}") from exc
        unknown = data.keys() - _ALLOWED_KEYS
        if unknown:
            raise ConfigError(f"Unknown configuration keys: {', '.join(sorted(unknown))}.")
        if type(data.get("schema_version")) is not int or data["schema_version"] != 1:
            raise ConfigError("schema_version must be the integer 1.")

    if "user" in data and (type(data["user"]) is not str or data["user"] != login):
        raise ConfigError("user must be the account associated with the invoking real UID.")
    profiles = data.get("profiles", [])
    if not isinstance(profiles, list) or any(type(profile) is not str for profile in profiles):
        raise ConfigError("profiles must be an array of profile names.")
    if len(profiles) != len(set(profiles)):
        raise ConfigError("profiles must not contain duplicates.")
    try:
        from package_manifest import PROFILES
    except ImportError:
        from .package_manifest import PROFILES
    unknown_profiles = set(profiles) - PROFILES
    if unknown_profiles:
        raise ConfigError(f"Unknown package profiles: {', '.join(sorted(unknown_profiles))}.")
    return InstallConfig(
        user=login,
        profiles=frozenset(profiles),
    )
