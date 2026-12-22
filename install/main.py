"""Apply the nlzOS post-installation configuration."""

import argparse
from contextlib import nullcontext
from fnmatch import fnmatchcase
from functools import cache
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib
from urllib.parse import urlsplit
from xml.etree import ElementTree


ZYPPER = "/usr/bin/zypper"
DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "config.toml"
HARDWARE_DETECTOR = Path(__file__).resolve().with_name("hardware.py")
DETECTION_GROUPS = ("all", "any", "none")
REPOSITORY_FLAGS = {
    "name": "--name",
    "enabled": ("--disable", "--enable"),
    "autorefresh": ("--no-refresh", "--refresh"),
    "priority": "--priority",
}
REPOSITORY_BASEARCH = re.compile(r"\$(?:basearch(?![A-Za-z0-9_])|\{basearch\})")
VARIANT_LABELS = {"tumbleweed": "openSUSE Tumbleweed", "slowroll": "openSUSE Slowroll"}
VARIANT_TARGETS = {"tumbleweed": "openSUSE_Tumbleweed", "slowroll": "openSUSE_Slowroll"}
OFFICIAL_REPOSITORY = re.compile(
    r"https?://(?:download|cdn)\.opensuse\.org/(?:"
    r"tumbleweed/repo/oss|update/tumbleweed|slowroll/repo/oss|update/slowroll/repo/oss"
    r")/?"
)
BASE_REPOSITORY = re.compile(
    r"https?://(?:download|cdn)\.opensuse\.org/(?:"
    r"(tumbleweed|slowroll)/repo/(?:oss|non-oss)|update/(tumbleweed|slowroll)(?:/repo/oss)?"
    r")/?"
)
REPOSITORY_VARIANT = re.compile(r"\$(?:opensuse_variant(?![A-Za-z0-9_])|\{opensuse_variant\})")


def load_rich():
    """Import Rich when a console is created, so --describe runs without it."""
    global box, Console, Panel, Table, Text
    try:
        from rich.console import Console
        from rich import box
        from rich.panel import Panel
        from rich.table import Table
        from rich.text import Text
    except ImportError as error:
        sys.exit(f"nlzOS: Could not start Rich from the openSUSE runtime: {error}")


def message(console, label, detail, style="cyan"):
    text = Text(f"  {label}  ", style=style)
    text.append(str(detail))
    console.print(text)


def handoff(console):
    message(console, "ZYPPER", "Review the output, proposed changes, and any signing-key prompts below.")


def show_summary(console, summary, title, style):
    table = Table(title=title, title_style=style, border_style="magenta", box=box.ASCII, expand=True)
    table.add_column("Stage", style="cyan", ratio=1)
    table.add_column("Result", ratio=3, overflow="fold")
    for label, value in summary.items():
        table.add_row(Text(label), Text(value))
    console.print(table)


def show_error(console, stage, error):
    console.print(Panel(Text(str(error)), title=Text(f"FAILED: {stage}", style="bold red"),
                        border_style="red", box=box.ASCII, expand=False))


def zypper_repositories():
    listing = subprocess.run([ZYPPER, "--xmlout", "--no-refresh", "repos", "--uri"],
                             stdout=subprocess.PIPE, check=True)
    repo_list = ElementTree.fromstring(listing.stdout).find("repo-list")
    if repo_list is None:
        raise ValueError("Zypper did not return a repository list")
    return repo_list.findall("repo")


def xml_package_names(root):
    names = set()
    for tag in ("to-install", "to-install-packages"):
        for parent in root.iter(tag):
            for node in parent.iter("solvable"):
                if node.get("kind", node.get("type", "package")) == "package" and node.get("name"):
                    names.add(node.get("name"))
    return names


def record_hardware_result(results_path, profile, status, detail):
    if results_path is None:
        return
    with results_path.open("a") as out:
        out.write(json.dumps({"profile": profile, "status": status, "detail": detail}) + "\n")


def check_environment_safety():
    """Use the bootstrap checks even when main.py is invoked directly."""
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise ValueError("Run from an interactive terminal to review Zypper prompts.")
    result = subprocess.run(["/bin/bash", Path(__file__).with_name("safety.sh")],
                            capture_output=True, text=True)
    variant = result.stdout.strip()
    if result.returncode or variant not in VARIANT_LABELS:
        raise ValueError(result.stderr.strip() or "Could not verify the installation target")
    return variant


def require_gpg(repo):
    if repo.get("gpgcheck") != "1" or not any(
        repo.get(field) == "1" for field in ("repo_gpgcheck", "pkg_gpgcheck")
    ):
        raise ValueError(f"repository {repo.attrib['alias']!r} does not have GPG checking enabled; review its settings before rerunning")


def official_repositories(variant, repositories):
    label = VARIANT_LABELS[variant]
    official = []
    for repo in repositories:
        alias = repo.attrib["alias"]
        urls = [item.text or "" for item in repo.findall("url")]
        if any(REPOSITORY_VARIANT.search(url) for url in urls):
            raise ValueError(f"repository {alias!r} contains unresolved $opensuse_variant; review its URL before rerunning")
        if repo.get("enabled") != "1":
            continue
        for url in urls:
            match = BASE_REPOSITORY.fullmatch(url)
            if not match:
                continue
            if (match.group(1) or match.group(2)) != variant:
                raise ValueError(f"Enabled repository {alias!r} belongs to the wrong openSUSE variant for {label}")
            require_gpg(repo)
        if urls and all(OFFICIAL_REPOSITORY.fullmatch(url) for url in urls):
            official.append(alias)
    if not official:
        raise ValueError(f"Enable an official {label} OSS or Update repository with GPG checking and rerun nlzOS")
    return official


def detect_system(variant, console, summary):
    repositories = zypper_repositories()
    official = official_repositories(variant, repositories)
    detail = f"{VARIANT_LABELS[variant]}\nOfficial repositories: {', '.join(sorted(official))}"
    summary["System"] = detail
    message(console, "OK", detail, "green")
    return repositories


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


def caller_overlay():
    """Return the profile override nlzOS-cc wrote for the sudo caller, if present.

    Only an install run by sudo has a caller whose home to look in; a direct
    root invocation has none. The file must be a regular file owned by that
    caller and not writable by anyone else, because root merges it blindly.
    """
    if os.geteuid() != 0:
        return None
    user = os.environ.get("SUDO_USER")
    if not user or user == "root":
        return None
    try:
        account = pwd.getpwnam(user)
    except KeyError:
        raise ValueError(f"SUDO_USER {user!r} is not a local account")

    path = Path(account.pw_dir) / ".config" / "nlzOS" / "config.toml"
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY)
    except FileNotFoundError:
        return None
    with os.fdopen(fd, "rb") as file:
        info = os.fstat(file.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ValueError(f"profile override {path} must be a regular file")
        if info.st_uid != account.pw_uid:
            raise ValueError(f"profile override {path} must be owned by {user}")
        if info.st_mode & 0o022:
            raise ValueError(f"profile override {path} must not be group- or world-writable")
        return path, tomllib.load(file)


def validate_defaults(path, defaults, profiles):
    if not string_list(defaults) or not defaults:
        raise ValueError(f"{path} must set default_profiles to a non-empty list of profile names")
    for name in defaults:
        if name not in profiles:
            raise ValueError(f"{path} references unknown profile {name!r}")
        if profile_is_automatic(profiles[name]):
            raise ValueError(f"{path} must not select automatic profile {name!r}")
    if "base" not in defaults:
        raise ValueError(f"{path} must keep the base profile selected")
    return defaults


@cache
def hardware_detector():
    """Load the detector contract without probing."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("nlzos_hardware", HARDWARE_DETECTOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def validate_detection(name, detection, catalog):
    if not isinstance(detection, dict) or not detection:
        raise ValueError(f"profile {name!r} detection must be a non-empty table")
    unknown_groups = set(detection) - set(DETECTION_GROUPS)
    if unknown_groups:
        raise ValueError(f"profile {name!r} detection has unknown groups: {', '.join(sorted(unknown_groups))}")
    seen = set()
    for group in DETECTION_GROUPS:
        if group not in detection:
            continue
        names = detection[group]
        if not string_list(names) or not names:
            raise ValueError(f"profile {name!r} detection.{group} must be a non-empty list of capability names")
        for cap in names:
            if cap not in catalog:
                raise ValueError(f"profile {name!r} detection.{group} references unknown capability {cap!r}")
            if cap in seen:
                raise ValueError(f"profile {name!r} detection repeats capability {cap!r}")
            seen.add(cap)


def profile_is_automatic(profile):
    return "detection" in profile


def detection_matches(detection, capabilities):
    for group in DETECTION_GROUPS:
        names = detection.get(group)
        if not names:
            continue
        values = [capabilities.get(name) for name in names]
        if group == "all" and not all(value is True for value in values):
            return False
        if group == "any" and not any(value is True for value in values):
            return False
        if group == "none" and not all(value is False for value in values):
            return False
    return True


def evaluate_profiles(profiles, defaults, capabilities):
    active = list(defaults)
    for name, profile in profiles.items():
        detection = profile.get("detection")
        if detection is not None and detection_matches(detection, capabilities):
            active.append(name)
    return list(dict.fromkeys(active))


def unique_json_object(pairs):
    document = dict(pairs)
    if len(document) != len(pairs):
        raise ValueError("duplicate object key")
    return document


def reject_json_constant(value):
    raise ValueError(f"invalid number {value}")


def run_detector():
    result = subprocess.run([sys.executable, "-IB", str(HARDWARE_DETECTOR), "--json"],
                            capture_output=True, text=True)
    if result.returncode != 0:
        raise ValueError(f"hardware detection failed (exit {result.returncode}): {result.stderr.strip()}")
    try:
        document = json.loads(result.stdout, object_pairs_hook=unique_json_object,
                              parse_constant=reject_json_constant)
    except (ValueError, RecursionError) as error:
        raise ValueError(f"hardware detector returned invalid JSON: {error}")
    return hardware_detector().validate(document)


def load_config(path, override=None):
    with path.open("rb") as file:
        config = tomllib.load(file)

    if "fingerprint_usb_ids" in config:
        raise ValueError("fingerprint_usb_ids is no longer supported")

    directory = config.get("script_directory")
    if not isinstance(directory, str) or not directory.strip():
        raise ValueError("script_directory must be a non-empty path string")
    directory = (path.parent / directory).resolve()
    if not directory.is_dir():
        raise ValueError(f"script_directory is not an existing directory: {directory}")

    repositories = config.get("repositories")
    validate_repositories(repositories)

    profiles = config.get("profiles")
    if not isinstance(profiles, dict):
        raise ValueError("profiles must be a table")
    catalog = frozenset(hardware_detector().CAPABILITIES)
    for name, profile in profiles.items():
        if not name.strip() or not isinstance(profile, dict) or not string_list(profile.get("packages")):
            raise ValueError(f"profile {name!r} must have a name and a list of package names")
        if any(character.isspace() for character in name):
            raise ValueError(f"profile name {name!r} must not contain whitespace")
        for package in profile["packages"]:
            if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_+.-]*", package) or package.lower().endswith(".rpm"):
                raise ValueError(f"profile {name!r} requires a plain RPM package name, not {package!r}")
        if "detection" in profile:
            validate_detection(name, profile["detection"], catalog)

    defaults = validate_defaults(path, config.get("default_profiles"), profiles)
    if override is not None:
        override_path, overlay = override
        extra = set(overlay) - {"default_profiles"}
        if extra:
            raise ValueError(f"{override_path} may only set default_profiles, found {', '.join(sorted(extra))}")
        defaults = validate_defaults(override_path, overlay.get("default_profiles"), profiles)

    dotfiles_repo = config.get("dotfiles_repo", "")
    if not isinstance(dotfiles_repo, str):
        raise ValueError("dotfiles_repo must be a string")

    flatpak = config.get("flatpak", {})
    if not isinstance(flatpak, dict) or flatpak.keys() - {"apps"}:
        raise ValueError("flatpak must be a table containing only apps")
    apps = flatpak.get("apps", [])
    if not isinstance(apps, list) or any(
        not isinstance(app, str) or len(app) > 255 or not re.fullmatch(
            r"[A-Za-z_][A-Za-z0-9_-]*(?:\.[A-Za-z_][A-Za-z0-9_-]*){2,}", app
        ) for app in apps
    ):
        raise ValueError("flatpak apps must be a list of plain application IDs")

    if directory == DEFAULT_CONFIG.parent / "scripts" and "desktop" in defaults and not (directory / "03_desktop.sh").is_file():
        raise ValueError(f"Missing bundled desktop script: {directory / '03_desktop.sh'}")

    return directory, repositories, profiles, defaults, dotfiles_repo.strip(), list(dict.fromkeys(apps))


def resolved_repository_url(url, variant):
    # Zypper expands $basearch itself; only the nlzOS token needs resolving.
    return REPOSITORY_VARIANT.sub(VARIANT_TARGETS[variant], url)


def normalized_repository_url(url, variant):
    url = resolved_repository_url(url, variant)
    return REPOSITORY_BASEARCH.sub("x86_64", url).rstrip("/")


def check_repository_aliases(repositories, variant, installed):
    current = {repo.attrib["alias"]: repo for repo in installed}

    # Check every existing alias before making any changes.
    for desired in repositories:
        alias, url = desired["alias"], desired["url"]
        if alias not in current:
            continue
        repo = current[alias]
        urls = [item.text or "" for item in repo.findall("url")]
        if ([item.rstrip("/") for item in urls] != [url.rstrip("/")]
                and [normalized_repository_url(item, variant) for item in urls]
                != [normalized_repository_url(url, variant)]):
            raise ValueError(f"repository {alias!r} has URL(s) {urls!r}, but the configuration resolves to "
                             f"{resolved_repository_url(url, variant)!r}; no source was changed")
        require_gpg(repo)
    return current


def reconcile_repositories(repositories, variant, console, summary):
    if not repositories:
        console.print("No additional repositories configured.")
        summary["Repositories"] = "None configured"
        return

    # The upgrade may have changed repository definitions since preflight.
    current = check_repository_aliases(repositories, variant, zypper_repositories())
    refresh = []
    changes_made = []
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
            handoff(console)
            subprocess.run([ZYPPER, "addrepo", "--gpgcheck", *options, "--",
                            resolved_repository_url(url, variant), alias], check=True)
            changes_made.append(f"Added {alias}")
        elif options:
            console.print(Text(f"Updating repository {alias}: {', '.join(changes)}."))
            handoff(console)
            subprocess.run([ZYPPER, "modifyrepo", *options, "--", alias], check=True)
            changes_made.append(f"Updated {alias}")
        else:
            message(console, "OK", f"Repository {alias} is already correct.", "green")
            continue

        summary["Repositories"] = "\n".join(changes_made)
        if desired.get("enabled", repo is None or repo.get("enabled") == "1"):
            refresh.append(alias)

    if refresh:
        console.print(Text(f"Refreshing changed repositories: {', '.join(refresh)}."))
        handoff(console)
        subprocess.run([ZYPPER, "refresh", "--", *refresh], check=True)
        summary["Repositories"] += f"\nRefreshed: {', '.join(refresh)}"
    if not changes_made:
        summary["Repositories"] = "Already correct"


def missing_packages(packages):
    result = subprocess.run(
        ["/usr/bin/rpm", "-qa", "--queryformat", "%{NAME}\n"],
        capture_output=True, text=True, check=True,
    )
    if result.stderr.strip() or not result.stdout.strip():
        raise ValueError(f"Could not read the installed RPM package list: {result.stderr.strip() or 'empty result'}")
    installed = set(result.stdout.splitlines())
    return [package for package in packages if package not in installed]


def refresh_repositories(console, summary):
    console.print(Text("Refreshing enabled repositories."))
    handoff(console)
    subprocess.run([ZYPPER, "refresh"], check=True)
    summary["Repository refresh"] = "Refreshed"
    message(console, "OK", "Repositories refreshed.", "green")


def upgrade_system(console, summary):
    console.print(Text("Starting the distribution upgrade."))
    handoff(console)
    result = subprocess.run([ZYPPER, "--no-refresh", "dup", "--no-force-resolution"])
    if result.returncode not in (0, 102):
        raise ValueError(f"Zypper exited with status {result.returncode}; review the output above")
    summary["Distribution upgrade"] = "Completed"
    message(console, "OK", "Distribution upgrade completed.", "green")
    return result.returncode == 102


def install_base(variant, base_packages, console, summary):
    packages = missing_packages(base_packages)
    if not packages:
        summary["Base packages"] = "Already installed"
        message(console, "OK", "Base packages are already installed.", "green")
        return False

    repositories = official_repositories(variant, zypper_repositories())
    options = [item for alias in repositories for item in ("--repo", alias)]
    console.print(Text(f"Installing missing base packages: {', '.join(packages)}"))
    handoff(console)
    result = subprocess.run([ZYPPER, "--no-refresh", "install", *options, "--name",
                             "--no-force-resolution", "--", *packages])
    if result.returncode not in (0, 102):
        raise ValueError(f"Zypper exited with status {result.returncode}; review the output above")
    remaining = missing_packages(base_packages)
    if remaining:
        raise ValueError(f"Base packages are still missing: {', '.join(remaining)}")
    summary["Base packages"] = f"Installed: {', '.join(packages)}"
    message(console, "OK", f"Installed base packages: {', '.join(packages)}", "green")
    return result.returncode == 102


def check_reboot(console, summary, needed):
    result = subprocess.run([ZYPPER, "--quiet", "needs-rebooting"])
    if result.returncode not in (0, 102):
        raise ValueError(f"Zypper could not check reboot status (exit {result.returncode})")
    if needed or result.returncode == 102:
        summary["Reboot"] = "Recommended; reboot manually when ready"
        message(console, "WARNING", summary["Reboot"], "yellow")
    else:
        summary["Reboot"] = "Not required"
        message(console, "OK", "No reboot required.", "green")


def install_profiles(profiles, active_profiles, console, summary):
    console.print(Text(f"Active profiles: {', '.join(active_profiles) or 'none'}"))
    packages = list(dict.fromkeys(
        package for name in active_profiles for package in profiles[name]["packages"]
    ))
    if not packages:
        console.print("No packages requested by active profiles.")
        summary["Profile packages"] = "None requested"
        return

    missing = missing_packages(packages)
    if not missing:
        console.print("All requested profile packages are already installed.")
        summary["Profile packages"] = "Already installed"
        return

    console.print(Text(f"Installing missing profile packages: {', '.join(missing)}"))
    handoff(console)
    result = subprocess.run([ZYPPER, "install", "--name", "--no-force-resolution", "--", *missing])
    if result.returncode not in (0, 102):
        raise ValueError(f"Zypper exited with status {result.returncode}; review the transaction output above")
    remaining = missing_packages(packages)
    if remaining:
        raise ValueError(f"Requested packages are still missing: {', '.join(remaining)}")
    console.print(Text(f"Installed profile packages: {', '.join(missing)}"))
    summary["Profile packages"] = f"Installed: {', '.join(missing)}"
    reboot = subprocess.run([ZYPPER, "--quiet", "needs-rebooting"])
    if result.returncode == 102 or reboot.returncode == 102:
        summary["Reboot"] = "Recommended; reboot manually when ready"
        message(console, "WARNING", summary["Reboot"], "yellow")
    if reboot.returncode not in (0, 102):
        raise ValueError(f"Zypper could not check reboot status (exit {reboot.returncode})")


def run_scripts(directory, active_profiles, console, summary, hardware_json=None, hardware_results=None):
    scripts = sorted(entry for entry in directory.iterdir() if entry.suffix == ".sh" and entry.is_file())
    if not scripts:
        console.print("No shell scripts to run.")
        summary["Scripts"] = "None found"
        return

    environment = {**os.environ, "INSTALLER_ACTIVE_PROFILES": " ".join(active_profiles)}
    if hardware_json is not None:
        environment["INSTALLER_HARDWARE_JSON"] = str(hardware_json)
    if hardware_results is not None:
        environment["INSTALLER_HARDWARE_RESULTS"] = str(hardware_results)
    completed = []
    for index, script in enumerate(scripts, start=1):
        message(console, f"MODULE {index}/{len(scripts)}", f"{script.name} (output follows)")
        result = subprocess.run(["/bin/bash", "--", str(script)], env=environment)
        if result.returncode:
            raise ValueError(f"{script.name} exited with status {result.returncode}; later scripts were not run")
        completed.append(script.name)
        message(console, "OK", f"Completed {script.name}.", "green")
        summary["Scripts"] = f"Completed {len(completed)}/{len(scripts)}: {', '.join(completed)}"


def install_user_apps(active_profiles, apps, console, summary):
    if "desktop" not in active_profiles:
        summary["User applications"] = "Skipped: desktop not selected"
        return False
    if not apps:
        summary["User applications"] = "Skipped: no applications requested"
        return False
    user, uid = os.environ.get("SUDO_USER", ""), os.environ.get("SUDO_UID", "")
    try:
        account = pwd.getpwnam(user)
        if not uid.isdecimal() or int(uid) == 0 or account.pw_uid != int(uid) or not account.pw_dir.startswith("/"):
            raise KeyError(user)
    except KeyError:
        summary["User applications"] = "Skipped: no valid non-root sudo caller"
        return False
    except OSError as error:
        summary["User applications"] = f"Warning: could not look up sudo caller: {error}"
        message(console, "WARNING", summary["User applications"], "yellow")
        return True

    command = ["/usr/bin/sudo", "-H", "-u", account.pw_name, "--", "/usr/bin/env", "-i",
               f"HOME={account.pw_dir}", f"USER={account.pw_name}", f"LOGNAME={account.pw_name}",
               "PATH=/usr/bin:/bin", f"TERM={os.environ.get('TERM', 'dumb')}", "/usr/bin/flatpak"]
    confirmed = []
    summary["User applications"] = "No changes confirmed"
    try:
        remotes = subprocess.run([*command, "remotes", "--user", "--show-disabled", "--columns=name,url,options"],
                                 check=True, capture_output=True, text=True)
        flathub = [line.split("\t") for line in remotes.stdout.splitlines() if line.split("\t", 1)[0] == "flathub"]
        if flathub:
            if len(flathub) != 1 or len(flathub[0]) not in (2, 3):
                raise ValueError("cannot interpret the existing flathub remote")
            url = flathub[0][1]
            options = flathub[0][2] if len(flathub[0]) == 3 else ""
            if url.rstrip("/") != "https://dl.flathub.org/repo" or {"disabled", "no-gpg-verify"}.intersection(item.strip() for item in options.split(",")):
                raise ValueError("existing user flathub remote has an unexpected URL or is disabled or untrusted")
        else:
            message(console, "FLATPAK", "Adding the official user Flathub remote; output follows.")
            subprocess.run([*command, "remote-add", "--user", "flathub", "https://dl.flathub.org/repo/flathub.flatpakrepo"], check=True)
            confirmed.append("Added user flathub remote")
            summary["User applications"] = "\n".join(confirmed)

        installed = subprocess.run([*command, "list", "--user", "--app", "--columns=application"],
                                   check=True, capture_output=True, text=True)
        existing = set(installed.stdout.splitlines())
        for app in apps:
            if app in existing:
                confirmed.append(f"Already installed: {app} (origin unchanged)")
            else:
                message(console, "FLATPAK", f"Installing {app}; review the output and prompts below.")
                subprocess.run([*command, "install", "--user", "--app", "flathub", app], check=True)
                confirmed.append(f"Installed: {app}")
            summary["User applications"] = "\n".join(confirmed)
        return False
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        summary["User applications"] = "\n".join([*confirmed, f"Warning: {error}"])
        message(console, "WARNING", summary["User applications"], "yellow")
        return True


def apply_user_dotfiles(active_profiles, dotfiles_repo):
    if not dotfiles_repo:
        return "Skipped: no dotfiles repository configured"
    user = os.environ.get("SUDO_USER")
    if not user or os.environ.get("SUDO_UID", "0") == "0":
        return "Skipped: no non-root sudo caller"
    if not {"cli", "desktop"}.intersection(active_profiles):
        return "Skipped: neither cli nor desktop selected"
    with Path(__file__).with_name("dotfiles.sh").open() as script:
        result = subprocess.run([
            "/usr/bin/sudo", "-H", "-u", user, "--", "/bin/bash", "-s", "--", dotfiles_repo,
        ], stdin=script, check=True, stdout=subprocess.PIPE, text=True)
    return result.stdout.strip()


def describe_config(path):
    """Return the schema version 2 document of a validated configuration.

    The caller's profile override is deliberately not read; its consumer owns it.
    Hardware detection rules stay internal; consumers only need the automatic flag.
    """
    _, _, profiles, defaults, _, _ = load_config(path, None)
    return {
        "schema": 2,
        "default_profiles": list(defaults),
        "profiles": {
            name: {"packages": list(profile["packages"]), "automatic": profile_is_automatic(profile)}
            for name, profile in profiles.items()
        },
    }


def snapper_post(pre_number, description, summary):
    """Close the installer-wide pre/post snapshot pair when one was opened.

    Best effort: a snapshot failure never fails the installation itself.
    Returns False only when a snapshot was due and could not be created.
    """
    if not pre_number:
        return True
    try:
        result = subprocess.run(
            ["snapper", "create", "--type", "post", "--pre-number", str(pre_number),
             "--cleanup-algorithm", "number", "--print-number", "--description", description],
            capture_output=True, text=True, check=False,
        )
        marker = os.environ.get("NLZOS_SNAPPER_STATE")
        if result.returncode == 0:
            if marker:
                Path(marker).unlink(missing_ok=True)
            number = result.stdout.strip().splitlines()[-1].strip() if result.stdout.strip() else ""
            if number.isdecimal():
                summary["Snapper"] = f"Post snapshot #{number} for pre #{pre_number}"
                return True
            summary["Snapper"] = f"Post snapshot created for pre #{pre_number} (number unavailable)"
            return True
    except OSError:
        pass
    summary["Snapper"] = f"Warning: could not create post snapshot for pre #{pre_number}"
    return False


def install_hardware_packages(profiles, automatic_active, console, summary, results_path=None):
    """Best-effort hardware packages: combined transaction, per-profile fallback.

    Returns (failed_profile_names, reboot_needed). Manual profile packages are
    installed separately and remain mandatory.
    """
    packages_by_profile = {name: list(profiles[name]["packages"]) for name in automatic_active}
    all_packages = list(dict.fromkeys(p for pkgs in packages_by_profile.values() for p in pkgs))
    if not all_packages:
        summary["Hardware packages"] = "None requested"
        return [], False
    missing = missing_packages(all_packages)
    if not missing:
        summary["Hardware packages"] = "Already installed"
        return [], False
    console.print(Text(f"Installing missing hardware packages: {', '.join(missing)}"))
    handoff(console)
    result = subprocess.run([ZYPPER, "install", "--name", "--no-force-resolution", "--", *missing])
    reboot = result.returncode == 102
    if result.returncode in (0, 102) and not missing_packages(all_packages):
        summary["Hardware packages"] = f"Installed: {', '.join(missing)}"
        message(console, "OK", "Hardware packages installed.", "green")
        return [], reboot
    if result.returncode in (0, 102):
        # Zypper reports success but some requested package is still absent.
        message(console, "WARNING", "Hardware package verification failed; configuration will be skipped for incomplete profiles.", "yellow")
        return list(automatic_active), reboot
    if result.returncode != 104:
        raise ValueError(f"Zypper exited with status {result.returncode}; hardware package transaction stopped")
    message(console, "INFO", "Some hardware packages are unavailable; retrying profiles individually.")
    failed = []
    for name in automatic_active:
        pkgs = missing_packages(packages_by_profile[name])
        if not pkgs:
            continue
        retry = subprocess.run([ZYPPER, "install", "--name", "--no-force-resolution", "--", *pkgs])
        reboot = reboot or retry.returncode == 102
        if retry.returncode == 104:
            failed.append(name)
            record_hardware_result(results_path, name, "skipped", "packages unavailable")
            message(console, "INFO", f"Hardware profile {name!r} packages unavailable; its configuration is skipped.", "yellow")
        elif retry.returncode not in (0, 102) or missing_packages(packages_by_profile[name]):
            raise ValueError(f"Zypper exited with status {retry.returncode}; hardware package retry stopped")
    still_missing = missing_packages(all_packages)
    installed = [p for p in missing if p not in still_missing]
    summary["Hardware packages"] = f"Installed: {', '.join(installed)}" if installed else "None installed"
    if failed:
        summary["Hardware packages"] += f"\nSkipped profiles: {', '.join(failed)}"
    return failed, reboot


def official_nvidia_repository(variant, repositories):
    """Return the alias of a verified, enabled official NVIDIA repository."""
    expected = f"/opensuse/{variant}"
    for repo in repositories:
        urls = [item.text or "" for item in repo.findall("url")]
        if not urls:
            continue
        urls_ok = True
        for url in urls:
            parsed = urlsplit(url)
            path = parsed.path.rstrip("/")
            if (parsed.scheme not in ("http", "https") or parsed.hostname != "download.nvidia.com"
                    or parsed.username or parsed.password or parsed.port is not None
                    or parsed.query or parsed.fragment or path != expected):
                urls_ok = False
                break
        if not urls_ok:
            continue
        if repo.get("enabled") != "1":
            continue
        require_gpg(repo)
        return repo.attrib["alias"]
    return None


def download_zypper_package(name, repo_alias):
    """Download one verified package into a temporary directory; return its path."""
    cache = tempfile.mkdtemp(prefix="nlzos-pkg-", dir="/run")
    try:
        result = subprocess.run(
            [ZYPPER, "--pkg-cache-dir", cache, "--xmlout", "--no-refresh",
             "download", "--from", repo_alias, name],
            capture_output=True, text=True,
        )
        if result.returncode == 104:
            shutil.rmtree(cache, ignore_errors=True)
            return None
        if result.returncode != 0:
            raise ValueError(f"Zypper download failed (exit {result.returncode})")
        root = ElementTree.fromstring(result.stdout)
        paths = [node.get("path") for node in root.iter("localpath") if node.get("path")]
        if len(paths) != 1 or not Path(paths[0]).is_file() or not str(Path(paths[0]).resolve()).startswith(str(Path(cache).resolve()) + "/"):
            raise ValueError("Zypper download did not report a usable package path")
        return cache, Path(paths[0])
    except Exception:
        shutil.rmtree(cache, ignore_errors=True)
        raise


def package_supplements(rpm_path):
    result = subprocess.run(["/usr/bin/rpm", "-qp", "--supplements", str(rpm_path)],
                            capture_output=True, text=True)
    if result.returncode != 0:
        raise ValueError("Could not inspect downloaded package metadata")
    supplements = []
    for inner in re.findall(r"modalias\(([^)]*)\)", result.stdout):
        if inner.startswith("kernel-") and ":" in inner:
            inner = inner.split(":", 1)[1]
        supplements.append(inner)
    return supplements


def install_nvidia_driver(document, variant, console, summary, results_path):
    """Use native openSUSE/NVIDIA hardware recommendations for all NVIDIA GPUs."""
    capabilities = document["capabilities"]
    if capabilities.get("gpu.nvidia") is not True:
        return False, False
    if capabilities.get("gpu.inventory-complete") is not True:
        record_hardware_result(results_path, "graphics", "warning", "graphics inventory incomplete; NVIDIA driver left unchanged")
        message(console, "WARNING", "Graphics inventory is incomplete; NVIDIA driver left unchanged.", "yellow")
        return True, False

    repositories = zypper_repositories()
    alias = official_nvidia_repository(variant, repositories)
    if alias is None:
        if variant != "tumbleweed":
            record_hardware_result(results_path, "graphics", "warning", "official Slowroll NVIDIA repository definition still points to Tumbleweed; left unchanged")
            message(console, "WARNING", "Official Slowroll NVIDIA repository definition points to Tumbleweed; NVIDIA driver left unchanged.", "yellow")
            return True, False
        repo_package = "openSUSE-repos-Tumbleweed-NVIDIA"
        if missing_packages([repo_package]):
            official = official_repositories(variant, repositories)
            options = [item for name in official for item in ("--repo", name)]
            console.print(Text(f"Installing NVIDIA repository definition: {repo_package}"))
            handoff(console)
            result = subprocess.run([ZYPPER, "--no-refresh", "install", *options, "--name",
                                     "--no-force-resolution", "--", repo_package])
            if result.returncode == 104:
                record_hardware_result(results_path, "graphics", "warning", "official NVIDIA repository definition unavailable; driver left unchanged")
                message(console, "WARNING", "Official NVIDIA repository definition is unavailable; driver left unchanged.", "yellow")
                return True, False
            if result.returncode not in (0, 102):
                raise ValueError(f"Zypper exited with status {result.returncode}; NVIDIA repository setup stopped")
            if missing_packages([repo_package]):
                raise ValueError("NVIDIA repository definition is still missing after installation")
        repositories = zypper_repositories()
        alias = official_nvidia_repository(variant, repositories)
        if alias is None:
            record_hardware_result(results_path, "graphics", "warning", "no verified official NVIDIA repository; driver left unchanged")
            message(console, "WARNING", "No verified official NVIDIA repository is available; driver left unchanged.", "yellow")
            return True, False

    console.print(Text(f"Refreshing verified NVIDIA repository: {alias}"))
    handoff(console)
    refreshed = subprocess.run([ZYPPER, "refresh", "--repo", alias])
    if refreshed.returncode == 105:
        raise ValueError("NVIDIA repository refresh was interrupted")
    if refreshed.returncode != 0:
        record_hardware_result(results_path, "graphics", "warning", "NVIDIA repository refresh failed; driver left unchanged")
        message(console, "WARNING", "NVIDIA repository refresh failed; driver left unchanged.", "yellow")
        return True, False

    try:
        dry_run = subprocess.run(
            [ZYPPER, "--xmlout", "--no-refresh", "inr", "--no-recommends", "--dry-run", "--repo", alias],
            capture_output=True, text=True,
        )
        if dry_run.returncode != 0:
            raise ValueError(f"Zypper hardware recommendation query failed (exit {dry_run.returncode})")
        candidates = [name for name in sorted(xml_package_names(ElementTree.fromstring(dry_run.stdout)))
                      if re.fullmatch(r"nvidia-open-driver-G[0-9]+-signed-kmp-meta", name)]
        if len(candidates) != 1:
            record_hardware_result(results_path, "graphics", "warning", "native recommendations did not select one signed NVIDIA driver meta package")
            message(console, "WARNING", "Native NVIDIA recommendations did not select one signed driver meta package; left unchanged.", "yellow")
            return True, False
        meta = candidates[0]
        downloaded = download_zypper_package(meta, alias)
        if downloaded is None:
            record_hardware_result(results_path, "graphics", "warning", "signed NVIDIA driver meta package unavailable")
            message(console, "WARNING", "Signed NVIDIA driver meta package is unavailable; left unchanged.", "yellow")
            return True, False
        cache, rpm_path = downloaded
        try:
            supplements = package_supplements(rpm_path)
        finally:
            shutil.rmtree(cache, ignore_errors=True)
        gpu_modaliases = [gpu.get("modalias") for gpu in document["hardware"].get("graphics", [])
                          if gpu.get("vendor") == "nvidia"]
        if not gpu_modaliases or any(not modalias for modalias in gpu_modaliases):
            raise ValueError("NVIDIA GPU modalias information is incomplete")
        for modalias in gpu_modaliases:
            if not any(fnmatchcase(modalias.lower(), pattern.lower()) for pattern in supplements):
                record_hardware_result(results_path, "graphics", "warning",
                                       f"native NVIDIA driver {meta} does not cover every visible NVIDIA GPU; left unchanged")
                message(console, "WARNING", "Native NVIDIA driver does not cover every visible NVIDIA GPU; left unchanged.", "yellow")
                return True, False
    except (ValueError, ElementTree.ParseError) as error:
        record_hardware_result(results_path, "graphics", "warning", str(error))
        message(console, "WARNING", f"NVIDIA driver selection failed: {error}", "yellow")
        return True, False

    if missing_packages([meta]):
        console.print(Text(f"Installing NVIDIA driver via {meta}"))
        handoff(console)
        result = subprocess.run([ZYPPER, "install", "--name", "--no-force-resolution", "--repo", alias, "--", meta])
        if result.returncode == 104:
            record_hardware_result(results_path, "graphics", "warning", "signed NVIDIA driver package unavailable")
            return True, False
        if result.returncode not in (0, 102):
            raise ValueError(f"Zypper exited with status {result.returncode}; NVIDIA driver transaction stopped")
        if missing_packages([meta]):
            raise ValueError("NVIDIA driver package is still missing after installation")
        secure = "Secure Boot enabled; signed open KMP selected" if capabilities.get("firmware.secure-boot") is True else "signed open KMP selected"
        summary["NVIDIA"] = f"Installed {meta}; {secure}"
        message(console, "OK", summary["NVIDIA"], "green")
        return False, True
    summary["NVIDIA"] = "Already installed"
    return False, False


def install_native_firmware(variant, console, summary, results_path):
    """Install only kernel-firmware packages selected by native modalias supplements."""
    repositories = official_repositories(variant, zypper_repositories())
    options = [item for name in repositories for item in ("--repo", name)]
    result = subprocess.run(
        [ZYPPER, "--xmlout", "--no-refresh", "inr", "--no-recommends", "--dry-run", *options],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        summary["Firmware packages"] = "Warning: native firmware recommendation check unavailable"
        message(console, "WARNING", summary["Firmware packages"], "yellow")
        return True, False
    try:
        candidates = [name for name in sorted(xml_package_names(ElementTree.fromstring(result.stdout)))
                      if re.fullmatch(r"kernel-firmware-[a-z0-9-]+", name)]
    except ElementTree.ParseError as error:
        summary["Firmware packages"] = f"Warning: could not parse firmware recommendations: {error}"
        message(console, "WARNING", summary["Firmware packages"], "yellow")
        return True, False
    if not candidates:
        summary["Firmware packages"] = "No additional firmware recommended"
        return False, False
    missing = missing_packages(candidates)
    if not missing:
        summary["Firmware packages"] = "Already installed"
        return False, False
    console.print(Text(f"Installing hardware-matched firmware packages: {', '.join(missing)}"))
    handoff(console)
    install = subprocess.run([ZYPPER, "install", "--name", "--no-force-resolution", *options, "--", *missing])
    if install.returncode == 104:
        summary["Firmware packages"] = "Warning: some firmware packages unavailable; remaining configuration continues"
        message(console, "WARNING", summary["Firmware packages"], "yellow")
        return True, False
    if install.returncode not in (0, 102):
        raise ValueError(f"Zypper exited with status {install.returncode}; firmware transaction stopped")
    summary["Firmware packages"] = f"Installed: {', '.join(missing)}"
    message(console, "OK", summary["Firmware packages"], "green")
    return False, install.returncode == 102


def aggregate_hardware_results(results_path, console, summary):
    """Validate and summarize hardware results; return (has_problems, needs_reboot, needs_login)."""
    statuses = {"configured", "unchanged", "skipped", "warning", "reboot", "login", "failed"}
    results = []
    malformed = False
    if results_path is not None:
        try:
            lines = results_path.read_text().splitlines()
        except OSError:
            lines = []
            malformed = True
        for line in lines:
            if not line.strip():
                continue
            try:
                record = json.loads(line, object_pairs_hook=unique_json_object)
                if (not isinstance(record, dict) or set(record) != {"profile", "status", "detail"}
                        or not isinstance(record["profile"], str) or not record["profile"].strip()
                        or record["status"] not in statuses
                        or not isinstance(record["detail"], str)):
                    raise ValueError
                results.append(record)
            except (ValueError, RecursionError):
                malformed = True
    if malformed:
        message(console, "WARNING", "Some hardware configuration results were malformed and ignored.", "yellow")
    if not results:
        summary["Hardware configuration"] = "No hardware configuration reported"
        return malformed, False, False
    summary["Hardware configuration"] = "\n".join(
        f"{r['profile']}: {r['status']} - {r['detail']}" for r in results
    )
    problems = [r for r in results if r["status"] in ("warning", "failed")]
    reboot = any(r["status"] == "reboot" for r in results)
    login = any(r["status"] == "login" for r in results)
    for r in problems:
        message(console, "WARNING", f"{r['profile']}: {r['detail']}", "yellow")
    return bool(problems) or malformed, reboot, login


def main():
    parser = argparse.ArgumentParser(description="Load the nlzOS installer configuration.")
    parser.add_argument("--config", type=Path,
                        help="configuration file (default: bundled config.toml plus the caller's profile override)")
    parser.add_argument("--describe", action="store_true",
                        help="print the validated configuration as JSON and exit")
    args = parser.parse_args()
    if args.describe:
        try:
            document = describe_config((args.config or DEFAULT_CONFIG).resolve())
        except (OSError, ValueError, RuntimeError) as error:
            print(f"nlzOS: {error}", file=sys.stderr)
            return 2
        print(json.dumps(document, indent=2, sort_keys=True))
        return 0

    snapper_pre = ""
    load_rich()
    plain = bool(os.environ.get("NO_COLOR")) or os.environ.get("TERM") == "dumb"
    console = Console(no_color=plain, color_system=None if plain else "auto")
    errors = Console(stderr=True, no_color=plain, color_system=None if plain else "auto")
    summary = dict.fromkeys((
        "System", "Repository refresh", "Distribution upgrade", "Base packages", "Reboot",
        "Repositories", "Snapper", "Hardware", "Active profiles", "Profile packages", "Hardware packages",
        "Firmware packages", "NVIDIA", "Scripts", "Hardware configuration", "Login",
        "User applications", "User dotfiles",
    ), "Not reached")

    stage_number = 0
    def heading(stage):
        nonlocal stage_number
        stage_number += 1
        console.print()
        console.rule(Text(f"SETUP {stage_number:02d} | {stage}", style="bold cyan"), style="magenta", characters="-")

    def stopped(stage, error, code=1):
        if snapper_pre:
            message(console, "INFO", f"Creating post-installation recovery snapshot for pre #{snapper_pre}...")
        if not snapper_post(snapper_pre, f"nlzOS: stopped at {stage}", summary):
            message(console, "WARNING", summary["Snapper"], "yellow")
        show_error(errors, stage, error)
        show_summary(console, summary, f"Run stopped: {stage}", "bold red")
        return code

    console.print(Panel(Text("System setup for openSUSE Tumbleweed and Slowroll\n"
                             "Bootstrap, packages, and user configuration in one run.\n"
                             "Review Zypper output and prompts as each stage runs."),
                        title=Text("nlzOS", style="bold magenta"),
                        border_style="magenta", box=box.ASCII, expand=False))

    heading("System detection")
    try:
        variant = check_environment_safety()
        snapper_pre = os.environ.get("NLZOS_SNAPPER_PRE", "")
        installed = detect_system(variant, console, summary)
    except subprocess.CalledProcessError as error:
        return stopped("System detection", f"Zypper exited with status {error.returncode}. Review its output.")
    except (OSError, ValueError, ElementTree.ParseError, KeyError) as error:
        return stopped("System detection", error)

    heading("Configuration")
    try:
        path = (args.config or DEFAULT_CONFIG).resolve()
        overrides = caller_overlay()
        script_directory, repositories, profiles, defaults, dotfiles_repo, apps = load_config(
            path, overrides)
        check_repository_aliases(repositories, variant, installed)
    except (OSError, ValueError, RuntimeError, KeyError) as error:
        return stopped("Configuration", f"could not validate {args.config or DEFAULT_CONFIG}: {error}", 2)

    message(console, "OK", f"Configuration loaded: {path}", "green")
    if overrides:
        message(console, "OK", f"Profile override: {overrides[0]}", "green")
    message(console, "PATH", f"Script directory: {script_directory}")

    heading("Repository refresh")
    try:
        refresh_repositories(console, summary)
    except subprocess.CalledProcessError as error:
        return stopped("Repository refresh", f"Zypper exited with status {error.returncode}. Review its output.")
    except (OSError, ValueError) as error:
        return stopped("Repository refresh", error)

    heading("Distribution upgrade")
    try:
        reboot_needed = upgrade_system(console, summary)
    except (OSError, ValueError) as error:
        return stopped("Distribution upgrade", error)

    heading("Base packages")
    try:
        reboot_needed = install_base(variant, profiles["base"]["packages"], console, summary) or reboot_needed
    except subprocess.CalledProcessError as error:
        return stopped("Base packages", f"Zypper exited with status {error.returncode}. Review its output.")
    except (OSError, ValueError, ElementTree.ParseError, KeyError) as error:
        return stopped("Base packages", error)

    heading("Reboot check")
    try:
        check_reboot(console, summary, reboot_needed)
    except (OSError, ValueError) as error:
        return stopped("Reboot check", error)

    heading("Repositories")
    summary["Repositories"] = "No changes confirmed"
    try:
        reconcile_repositories(repositories, variant, console, summary)
    except subprocess.CalledProcessError as error:
        return stopped("Repository management", f"Zypper exited with status {error.returncode}. Review its output.")
    except (OSError, ValueError, ElementTree.ParseError, KeyError) as error:
        return stopped("Repository management", error)

    heading("Hardware detection")
    summary["Hardware"] = "Detection incomplete"
    hardware_dir = None
    hardware_json = hardware_results = None
    hardware_warning = False
    try:
        try:
            animate = console.is_terminal and not plain and console.encoding.lower().replace("-", "") == "utf8" and os.environ.get("TERM") != "linux"
            with console.status("Checking hardware...", spinner="line", spinner_style="magenta") if animate else nullcontext():
                document = run_detector()
        except (OSError, ValueError) as error:
            return stopped("Hardware detection", error)
        capabilities = document["capabilities"]
        hardware_dir = tempfile.mkdtemp(prefix="nlzos-", dir="/run")
        os.chmod(hardware_dir, 0o700)
        hardware_json = Path(hardware_dir) / "hardware.json"
        hardware_results = Path(hardware_dir) / "results.jsonl"
        hardware_json.write_text(json.dumps(document))
        os.chmod(hardware_json, 0o600)
        hardware_results.touch()
        os.chmod(hardware_results, 0o600)
        diagnostics = document["diagnostics"]
        diagnostic_warning = False
        for diagnostic in diagnostics:
            severity = diagnostic["severity"]
            detail = f"{diagnostic['subsystem']}: {diagnostic['message']}"
            if severity in ("warning", "error"):
                diagnostic_warning = True
                message(console, "WARNING", detail, "yellow")
            else:
                message(console, "INFO", detail)
        summary["Hardware"] = f"Detected ({len(diagnostics)} diagnostics)" if diagnostics else "Detected"
        message(console, "OK", "Hardware inventory captured.", "green")

        active_profiles = evaluate_profiles(profiles, defaults, capabilities)
        automatic_active = [name for name in active_profiles if profile_is_automatic(profiles[name])]
        summary["Active profiles"] = ", ".join(active_profiles) or "None"
        message(console, "PROFILES", summary["Active profiles"])

        bundled_script_directory = DEFAULT_CONFIG.parent / "scripts"
        desktop_script = bundled_script_directory / "03_desktop.sh"
        if "desktop" in active_profiles and script_directory == bundled_script_directory:
            heading("Desktop preflight")
            environment = {**os.environ, "INSTALLER_ACTIVE_PROFILES": " ".join(active_profiles)}
            try:
                subprocess.run(["/bin/bash", "--", str(desktop_script), "--check"], env=environment, check=True)
            except (OSError, subprocess.CalledProcessError) as error:
                return stopped("Desktop preflight", error)
            message(console, "OK", "Desktop preflight passed; nothing to do.", "green")

        heading("Profile packages")
        summary["Profile packages"] = "No installs confirmed"
        try:
            install_profiles(profiles, defaults, console, summary)
        except subprocess.CalledProcessError as error:
            detail = (error.stderr or "").strip() or "Review the transaction output."
            return stopped("Package management", f"Zypper exited with status {error.returncode}. {detail}")
        except (OSError, ValueError) as error:
            return stopped("Package management", error)

        heading("Hardware packages")
        summary["Hardware packages"] = "No installs confirmed"
        hardware_warning = diagnostic_warning
        hardware_reboot = False
        try:
            failed_auto, hardware_reboot = install_hardware_packages(
                profiles, automatic_active, console, summary, hardware_results)
            firmware_warning, firmware_reboot = install_native_firmware(
                variant, console, summary, hardware_results)
            nvidia_warning, nvidia_reboot = install_nvidia_driver(
                document, variant, console, summary, hardware_results)
        except (OSError, ValueError) as error:
            return stopped("Hardware packages", error)
        hardware_warning = hardware_warning or bool(failed_auto) or firmware_warning or nvidia_warning
        hardware_reboot = hardware_reboot or firmware_reboot or nvidia_reboot
        if hardware_reboot:
            summary["Reboot"] = "Recommended; reboot manually when ready"
            message(console, "WARNING", summary["Reboot"], "yellow")

        script_profiles = [name for name in active_profiles if name not in failed_auto]
        heading("Shell scripts")
        summary["Scripts"] = "None completed"
        try:
            run_scripts(script_directory, script_profiles, console, summary, hardware_json, hardware_results)
        except (OSError, ValueError) as error:
            return stopped("Script execution", error)

        result_warning, results_reboot, results_login = aggregate_hardware_results(
            hardware_results, console, summary)
        hardware_warning = hardware_warning or result_warning
        if results_reboot:
            summary["Reboot"] = "Recommended; reboot manually when ready"
            message(console, "WARNING", summary["Reboot"], "yellow")
        if results_login:
            summary["Login"] = "Sign out and back in to apply user-session changes"
            message(console, "INFO", summary["Login"], "yellow")
    finally:
        if hardware_dir is not None:
            shutil.rmtree(hardware_dir, ignore_errors=True)

    heading("User applications")
    flatpak_warning = install_user_apps(active_profiles, apps, console, summary)
    message(console, "RESULT", summary["User applications"])

    heading("User dotfiles")
    message(console, "INFO", "Dotfiles output may follow; this stage may be skipped.")
    try:
        summary["User dotfiles"] = apply_user_dotfiles(active_profiles, dotfiles_repo)
        message(console, "RESULT", summary["User dotfiles"])
    except subprocess.CalledProcessError as error:
        summary["User dotfiles"] = "Failed"
        return stopped("User dotfiles",
                       f"Dotfiles stage exited with status {error.returncode}. Review its output above.")
    except OSError as error:
        summary["User dotfiles"] = "Failed"
        return stopped("User dotfiles", error)

    warn = flatpak_warning or hardware_warning
    if snapper_pre:
        message(console, "INFO", f"Creating post-installation recovery snapshot for pre #{snapper_pre}...")
    if not snapper_post(snapper_pre, "nlzOS: installation complete", summary):
        warn = True
        message(console, "WARNING", summary["Snapper"], "yellow")
    show_summary(console, summary, "Installation complete with warnings" if warn else "Installation complete", "bold yellow" if warn else "bold magenta")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("nlzOS: interrupted.", file=sys.stderr)
        sys.exit(130)
