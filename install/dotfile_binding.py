"""Read the installer’s dotfiles branch configuration."""

from dataclasses import dataclass
from pathlib import Path
import tomllib


class DotfileBindingError(ValueError):
    pass


@dataclass(frozen=True)
class DotfileBinding:
    repository: str
    branch: str
    status: str


def load_dotfile_binding(path: Path) -> DotfileBinding:
    try:
        with path.open("rb") as stream:
            data = tomllib.load(stream)
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError) as exc:
        raise DotfileBindingError(f"Cannot read dotfiles binding: {exc}") from exc
    if (set(data) != {"schema_version", "status", "repository", "branch"} or
            type(data["schema_version"]) is not int or data["schema_version"] != 1 or
            data["status"] not in ("draft", "ready") or
            data["repository"] != "https://github.com/noeltz/dotfiles.git" or
            data["branch"] != "main"):
        raise DotfileBindingError("Invalid dotfiles binding; expected the main branch.")
    return DotfileBinding(data["repository"], data["branch"], data["status"])
