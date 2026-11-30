"""Read the installer revision's explicit dotfiles checkout binding."""

from dataclasses import dataclass
from pathlib import Path
import re
import tomllib


class DotfileBindingError(ValueError):
    pass


@dataclass(frozen=True)
class DotfileBinding:
    repository: str
    revision: str
    status: str


def load_dotfile_binding(path: Path) -> DotfileBinding:
    try:
        with path.open("rb") as stream:
            data = tomllib.load(stream)
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise DotfileBindingError(f"Cannot read dotfiles binding: {exc}") from exc
    if (set(data) != {"schema_version", "status", "repository", "revision"} or
            type(data["schema_version"]) is not int or data["schema_version"] != 1 or
            data["status"] not in ("draft", "ready") or
            data["repository"] != "https://github.com/noeltz/dotfiles.git" or
            not isinstance(data["revision"], str)):
        raise DotfileBindingError("Invalid dotfiles binding.")
    if data["status"] == "ready" and not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", data["revision"]):
        raise DotfileBindingError("A ready dotfiles binding needs a complete Git commit ID.")
    if data["status"] == "draft" and data["revision"] and not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", data["revision"]):
        raise DotfileBindingError("Invalid draft dotfiles revision.")
    return DotfileBinding(data["repository"], data["revision"], data["status"])
