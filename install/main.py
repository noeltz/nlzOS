"""Reconcile configured repositories and package profiles."""

import argparse
from pathlib import Path
import re
import subprocess
import sys
import tomllib
from urllib.parse import urlsplit
from xml.etree import ElementTree

try:
    from rich.console import Console
    from rich.text import Text
except ImportError as error:
    sys.exit(f"nlzOS: Could not start Rich from the Tumbleweed runtime: {error}")


ZYPPER = "/usr/bin/zypper"
REPOSITORY_FLAGS = {
    "name": "--name",
    "enabled": ("--disable", "--enable"),
    "autorefresh": ("--no-refresh", "--refresh"),
    "priority": "--priority",
}


def string_list(value):
    return isinstance(value, list) and all(
        isinstance(item, str) and item.strip() for item in value
    )


def validate_repositories(repositories):
    if not isinstance(repositories, list):
        raise ValueError("repositories must be an array of tables")

    aliases = set()
    for repository in repositories:
        if not isinstance(repository, dict):
            raise ValueError("repositories must be an array of tables")
        alias = repository.get("alias")
        if (not isinstance(alias, str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", alias)
                or alias.isdecimal()):
            raise ValueError("repository alias must use letters, digits, underscores, dots or hyphens, and must not be a number")
        if alias in aliases:
            raise ValueError(f"duplicate repository alias {alias!r}")
        aliases.add(alias)
        unknown = repository.keys() - {"alias", "url", *REPOSITORY_FLAGS}
        if unknown:
            raise ValueError(f"repository {alias!r} has unknown fields: {', '.join(sorted(unknown))}")

        url = repository.get("url")
        if not isinstance(url, str) or not url.startswith("https://") or re.search(r"[\s\x00-\x1f\x7f\\]", url):
            raise ValueError(f"repository {alias!r} requires a direct HTTPS URL")
        parsed = urlsplit(url)
        if not parsed.hostname or parsed.username is not None or "#" in url or "?" in url or parsed.path.rstrip("/").lower().endswith(".repo"):
            raise ValueError(f"repository {alias!r} requires a direct HTTPS URL without credentials, queries, or fragments")

        if "name" in repository and not string_list([repository["name"]]):
            raise ValueError(f"repository {alias!r} name must be a non-empty string")
        for field in ("enabled", "autorefresh"):
            if field in repository and type(repository[field]) is not bool:
                raise ValueError(f"repository {alias!r} {field} must be a boolean")
        if "priority" in repository and (type(repository["priority"]) is not int or not 1 <= repository["priority"] <= 2_147_483_647):
            raise ValueError(f"repository {alias!r} priority must be a positive 32-bit integer")


def load_config(path):
    with path.open("rb") as file:
        config = tomllib.load(file)

    directory = config.get("script_directory")
    if not isinstance(directory, str) or not directory.strip():
        raise ValueError("script_directory must be a non-empty path string")

    repositories = config.get("repositories")
    validate_repositories(repositories)

    profiles = config.get("profiles")
    if not isinstance(profiles, dict):
        raise ValueError("profiles must be a table")
    for name, profile in profiles.items():
        if not name.strip() or not isinstance(profile, dict) or not string_list(profile.get("packages")):
            raise ValueError(f"profile {name!r} must have a name and a list of package names")
        for package in profile["packages"]:
            if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_+.-]*", package) or package.lower().endswith(".rpm"):
                raise ValueError(f"profile {name!r} requires a plain RPM package name, not {package!r}")
        if "detection" in profile and not string_list([profile["detection"]]):
            raise ValueError(f"profile {name!r} detection must be a non-empty string")

    defaults = config.get("default_profiles")
    if not string_list(defaults):
        raise ValueError("default_profiles must be a list of profile names")
    for name in defaults:
        if name not in profiles:
            raise ValueError(f"default_profiles references unknown profile {name!r}")

    return (path.parent / directory).resolve(), repositories, profiles, list(dict.fromkeys(defaults))


def reconcile_repositories(repositories, console):
    if not repositories:
        console.print("No additional repositories configured.")
        return

    listing = subprocess.run(
        [ZYPPER, "--xmlout", "--no-refresh", "repos", "--uri"],
        stdout=subprocess.PIPE, check=True,
    )
    repo_list = ElementTree.fromstring(listing.stdout).find("repo-list")
    if repo_list is None:
        raise ValueError("Zypper did not return a repository list")
    current = {repo.attrib["alias"]: repo for repo in repo_list.findall("repo")}

    # Check every existing alias before making any changes.
    for desired in repositories:
        alias, url = desired["alias"], desired["url"]
        if alias not in current:
            continue
        repo = current[alias]
        urls = [item.text or "" for item in repo.findall("url")]
        if [item.rstrip("/") for item in urls] != [url.rstrip("/")]:
            raise ValueError(f"repository {alias!r} has URL(s) {urls!r}, but configuration requests {url!r}; no source was changed")
        if repo.get("gpgcheck") != "1" or not any(
            repo.get(field) == "1" for field in ("repo_gpgcheck", "pkg_gpgcheck")
        ):
            raise ValueError(f"repository {alias!r} does not have GPG checking enabled; review its settings before rerunning")

    refresh = []
    for desired in repositories:
        alias, url = desired["alias"], desired["url"]
        repo = current.get(alias)
        options = []
        changes = []
        for field, flags in REPOSITORY_FLAGS.items():
            if field not in desired:
                continue
            value = desired[field]
            expected = str(int(value)) if isinstance(value, bool) else str(value)
            if repo is not None and repo.get(field) == expected:
                continue
            changes.append(f"{field}={value!r}")
            options.extend([flags[int(value)]] if isinstance(flags, tuple) else [flags, expected])

        if repo is None:
            console.print(Text(f"Adding repository {alias}."))
            subprocess.run([ZYPPER, "addrepo", "--gpgcheck", *options, "--", url, alias], check=True)
        elif options:
            console.print(Text(f"Updating repository {alias}: {', '.join(changes)}."))
            subprocess.run([ZYPPER, "modifyrepo", *options, "--", alias], check=True)
        else:
            console.print(Text(f"Repository {alias} is already correct."))
            continue

        if desired.get("enabled", repo is None or repo.get("enabled") == "1"):
            refresh.append(alias)

    if refresh:
        console.print(Text(f"Refreshing changed repositories: {', '.join(refresh)}."))
        subprocess.run([ZYPPER, "refresh", "--", *refresh], check=True)


def missing_packages(packages):
    result = subprocess.run(
        ["/usr/bin/rpm", "-qa", "--queryformat", "%{NAME}\n"],
        capture_output=True, text=True, check=True,
    )
    if result.stderr.strip() or not result.stdout.strip():
        raise ValueError(f"Could not read the installed RPM package list: {result.stderr.strip() or 'empty result'}")
    installed = set(result.stdout.splitlines())
    return [package for package in packages if package not in installed]


def install_profiles(profiles, active_profiles, console):
    console.print(Text(f"Active profiles: {', '.join(active_profiles) or 'none'}"))
    packages = list(dict.fromkeys(
        package for name in active_profiles for package in profiles[name]["packages"]
    ))
    if not packages:
        console.print("No packages requested by active profiles.")
        return

    missing = missing_packages(packages)
    if not missing:
        console.print("All requested profile packages are already installed.")
        return

    console.print(Text(f"Installing missing profile packages: {', '.join(missing)}"))
    result = subprocess.run([ZYPPER, "install", "--name", "--no-force-resolution", "--", *missing])
    if result.returncode not in (0, 102):
        raise ValueError(f"Zypper exited with status {result.returncode}; review the transaction output above")
    remaining = missing_packages(packages)
    if remaining:
        raise ValueError(f"Requested packages are still missing: {', '.join(remaining)}")
    console.print(Text(f"Installed profile packages: {', '.join(missing)}"))
    reboot = subprocess.run([ZYPPER, "--quiet", "needs-rebooting"])
    if result.returncode == 102 or reboot.returncode == 102:
        console.print("Zypper recommends a reboot. Reboot manually when ready.")
    if reboot.returncode not in (0, 102):
        raise ValueError(f"Zypper could not check reboot status (exit {reboot.returncode})")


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
        script_directory, repositories, profiles, active_profiles = load_config(path)
    except (OSError, ValueError, RuntimeError) as error:
        Console(stderr=True).print(Text(f"Could not load configuration {args.config}: {error}", style="red"))
        return 2

    console.print(Text(f"Configuration loaded: {path}"))
    console.print(Text(f"Script directory: {script_directory}"))
    try:
        reconcile_repositories(repositories, console)
    except subprocess.CalledProcessError as error:
        Console(stderr=True).print(Text(f"Repository management stopped: Zypper exited with status {error.returncode}. Review the repository status and Zypper output.", style="red"))
        return 1
    except (OSError, ValueError, ElementTree.ParseError, KeyError) as error:
        Console(stderr=True).print(Text(f"Repository management stopped: {error}", style="red"))
        return 1

    try:
        install_profiles(profiles, active_profiles, console)
    except subprocess.CalledProcessError as error:
        Console(stderr=True).print(Text(f"Package management stopped: RPM exited with status {error.returncode}. {error.stderr.strip()}", style="red"))
        return 1
    except (OSError, ValueError) as error:
        Console(stderr=True).print(Text(f"Package management stopped: {error}", style="red"))
        return 1

    console.print("System preparation, repository reconciliation, and package profiles complete.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
