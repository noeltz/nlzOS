"""Load the nlzOS configuration after system preparation."""

import argparse
from pathlib import Path
import sys
import tomllib

try:
    from rich.console import Console
    from rich.text import Text
except ImportError as error:
    sys.exit(f"nlzOS: Could not start Rich from the Tumbleweed runtime: {error}")


def string_list(value):
    return isinstance(value, list) and all(
        isinstance(item, str) and item.strip() for item in value
    )


def load_config(path):
    with path.open("rb") as file:
        config = tomllib.load(file)

    directory = config.get("script_directory")
    if not isinstance(directory, str) or not directory.strip():
        raise ValueError("script_directory must be a non-empty path string")

    repositories = config.get("repositories")
    if not isinstance(repositories, list) or not all(
        isinstance(repository, dict) for repository in repositories
    ):
        raise ValueError("repositories must be an array of tables")

    profiles = config.get("profiles")
    if not isinstance(profiles, dict):
        raise ValueError("profiles must be a table")
    for name, profile in profiles.items():
        if not name.strip() or not isinstance(profile, dict) or not string_list(profile.get("packages")):
            raise ValueError(f"profile {name!r} must have a name and a list of package names")
        if "detection" in profile and not string_list([profile["detection"]]):
            raise ValueError(f"profile {name!r} detection must be a non-empty string")

    defaults = config.get("default_profiles")
    if not string_list(defaults):
        raise ValueError("default_profiles must be a list of profile names")
    for name in defaults:
        if name not in profiles:
            raise ValueError(f"default_profiles references unknown profile {name!r}")

    return (path.parent / directory).resolve()


def main():
    parser = argparse.ArgumentParser(description="Load the nlzOS installer configuration.")
    parser.add_argument("--config", type=Path, default=Path(__file__).resolve().parents[1] / "config.toml")
    args = parser.parse_args()
    console = Console()
    console.print(Text(
        "+-------------+\n"
        "|  n l z O S  |\n"
        "+-------------+",
        style="bold magenta",
    ))

    try:
        path = args.config.resolve()
        script_directory = load_config(path)
    except (OSError, ValueError, RuntimeError) as error:
        Console(stderr=True).print(Text(f"Could not load configuration {args.config}: {error}", style="red"))
        return 2

    console.print(Text(f"Configuration loaded: {path}"))
    console.print(Text(f"Script directory: {script_directory}"))
    console.print("System preparation complete. Configuration was validated but not applied.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
