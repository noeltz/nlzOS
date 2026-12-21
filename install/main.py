"""Apply the nlzOS post-installation configuration."""

import argparse
from contextlib import nullcontext
import json
import os
from pathlib import Path
import pwd
import re
import stat
import subprocess
import sys
import tomllib
from urllib.parse import urlsplit
from xml.etree import ElementTree


ZYPPER = "/usr/bin/zypper"
DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "config.toml"
VM_DETECTIONS = {"oracle": "virtualbox", "vmware": "vmware", "kvm": "kvm", "microsoft": "hyperv"}
DETECTIONS = {"laptop", "fingerprint", *VM_DETECTIONS.values()}
PORTABLE_CHASSIS = {8, 9, 10, 14, 30, 31, 32}
REPOSITORY_FLAGS = {
    "name": "--name",
    "enabled": ("--disable", "--enable"),
    "autorefresh": ("--no-refresh", "--refresh"),
    "priority": "--priority",
}
REPOSITORY_BASEARCH = re.compile(r"\$(?:basearch(?![A-Za-z0-9_])|\{basearch\})")
RUNTIME_PACKAGES = ("chezmoi", "git", "curl", "unzip", "fontconfig",
                    "zram-generator", "xdg-user-dirs")
VARIANTS = {"opensuse-tumbleweed": "tumbleweed", "opensuse-slowroll": "slowroll"}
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


def system_variant():
    for path in (Path("/etc/os-release"), Path("/usr/lib/os-release")):
        try:
            content = path.read_text()
        except OSError:
            continue
        for line in content.splitlines():
            name, _, value = line.partition("=")
            if name != "ID":
                continue
            identifier = value.strip().strip("\"'")
            if identifier not in VARIANTS:
                raise ValueError(f"Unsupported distribution ID {identifier or '(empty)'!r}; "
                                 "nlzOS supports openSUSE Tumbleweed and Slowroll")
            return VARIANTS[identifier]
    raise ValueError("Could not read the distribution ID from /etc/os-release")


def repair_token_repositories(variant, repositories, console):
    repaired = []
    for repo in repositories:
        alias = repo.attrib["alias"]
        urls = [item.text or "" for item in repo.findall("url")]
        if not any(REPOSITORY_VARIANT.search(url) for url in urls):
            continue
        if len(urls) != 1:
            raise ValueError(f"repository {alias!r} has URL(s) {urls!r} containing the installer "
                             f"variable $opensuse_variant; remove it with 'zypper removerepo {alias}' "
                             "and rerun nlzOS")
        # A literal $opensuse_variant can only come from an interrupted nlzOS run.
        options = ["--gpgcheck" if repo.get("gpgcheck") == "1" else "--no-gpgcheck",
                   "--name", repo.get("name", alias),
                   "--enable" if repo.get("enabled") == "1" else "--disable",
                   "--refresh" if repo.get("autorefresh") == "1" else "--no-refresh",
                   "--priority", repo.get("priority", "99")]
        console.print(Text(f"Repairing repository {alias}: resolving $opensuse_variant."))
        subprocess.run([ZYPPER, "removerepo", "--", alias], check=True)
        subprocess.run([ZYPPER, "addrepo", *options, "--",
                        resolved_repository_url(urls[0], variant), alias], check=True)
        repaired.append(alias)
    return repaired


def detect_system(console, summary):
    variant = system_variant()
    label = VARIANT_LABELS[variant]
    found = {name: set() for name in VARIANT_LABELS}
    repositories = zypper_repositories()
    repaired = repair_token_repositories(variant, repositories, console)
    for repo in repositories:
        if repo.get("enabled") != "1":
            continue
        for item in repo.findall("url"):
            match = BASE_REPOSITORY.fullmatch(item.text or "")
            if match:
                found[match.group(1) or match.group(2)].add(repo.attrib["alias"])

    foreign = "slowroll" if variant == "tumbleweed" else "tumbleweed"
    if found[foreign]:
        raise ValueError(
            f"Enabled {VARIANT_LABELS[foreign]} repositories are active on this {label} system: "
            f"{', '.join(sorted(found[foreign]))}; finish the conversion with "
            "opensuse-migration-tool or zypper dup before running nlzOS"
        )
    if not found[variant]:
        raise ValueError(f"Enable an official {label} OSS or Update repository with GPG checking "
                         "and rerun nlzOS")
    detail = f"{label}\nOfficial repositories: {', '.join(sorted(found[variant]))}"
    if repaired:
        detail += f"\nRepaired repositories: {', '.join(repaired)}"
    summary["System"] = detail
    message(console, "OK", detail, "green")
    return variant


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
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"profile override {path} must be a regular file, not a symlink or directory")
    if info.st_uid != account.pw_uid:
        raise ValueError(f"profile override {path} must be owned by {user}")
    if info.st_mode & 0o022:
        raise ValueError(f"profile override {path} must not be group- or world-writable")
    return path


def load_profile_override(path, profiles):
    """Read the only key the override may set, and return its profile list."""
    with path.open("rb") as file:
        overlay = tomllib.load(file)
    extra = set(overlay) - {"default_profiles"}
    if extra:
        raise ValueError(f"{path} may only set default_profiles, found {', '.join(sorted(extra))}")

    defaults = overlay.get("default_profiles")
    if not string_list(defaults) or not defaults:
        raise ValueError(f"{path} must set default_profiles to a non-empty list of profile names")
    for name in defaults:
        if name not in profiles:
            raise ValueError(f"{path} references unknown profile {name!r}")
        if profiles[name].get("detection"):
            raise ValueError(f"{path} must not select detected profile {name!r}")
    if "base" not in defaults:
        raise ValueError(f"{path} must keep the base profile selected")
    return defaults


def load_config(path, override_path=None):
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
        if any(character.isspace() for character in name):
            raise ValueError(f"profile name {name!r} must not contain whitespace")
        for package in profile["packages"]:
            if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_+.-]*", package) or package.lower().endswith(".rpm"):
                raise ValueError(f"profile {name!r} requires a plain RPM package name, not {package!r}")
        if "detection" in profile:
            detection = profile["detection"]
            if not isinstance(detection, str) or detection not in DETECTIONS:
                raise ValueError(f"profile {name!r} has unsupported detection {detection!r}")

    defaults = config.get("default_profiles")
    if not string_list(defaults):
        raise ValueError("default_profiles must be a list of profile names")
    for name in defaults:
        if name not in profiles:
            raise ValueError(f"default_profiles references unknown profile {name!r}")

    if override_path is not None:
        defaults = load_profile_override(override_path, profiles)

    usb_ids = config.get("fingerprint_usb_ids", [])
    if not string_list(usb_ids) or any(not re.fullmatch(r"[0-9a-fA-F]{4}:[0-9a-fA-F]{4}", item) for item in usb_ids):
        raise ValueError("fingerprint_usb_ids must be a list of USB IDs in vendor:product hexadecimal format")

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

    return (path.parent / directory).resolve(), repositories, profiles, defaults, {item.lower() for item in usb_ids}, dotfiles_repo.strip(), list(dict.fromkeys(apps))


def detect_hardware(usb_ids, console, summary):
    matches = set()
    virtualization = "unavailable"
    try:
        result = subprocess.run(["/usr/bin/systemd-detect-virt", "--vm"], capture_output=True, text=True)
        value = result.stdout.strip()
        if result.returncode == 0 and value:
            virtualization = value
            if value in VM_DETECTIONS:
                matches.add(VM_DETECTIONS[value])
        elif result.returncode == 1 and value == "none":
            virtualization = "none"
    except OSError:
        pass

    laptop = "unavailable"
    try:
        chassis = int(Path("/sys/class/dmi/id/chassis_type").read_text().strip())
        if chassis in PORTABLE_CHASSIS:
            matches.add("laptop")
            laptop = f"detected (chassis type {chassis})"
        else:
            laptop = f"not matched (chassis type {chassis})"
    except (OSError, ValueError):
        pass

    fingerprint = "no USB IDs configured"
    if usb_ids:
        found = set()
        try:
            for device in Path("/sys/bus/usb/devices").iterdir():
                try:
                    vendor = (device / "idVendor").read_text().strip().lower()
                    product = (device / "idProduct").read_text().strip().lower()
                except (OSError, ValueError):
                    continue
                usb_id = f"{vendor}:{product}"
                if usb_id in usb_ids:
                    found.add(usb_id)
            fingerprint = "no configured USB ID matched"
        except OSError:
            fingerprint = "USB device information unavailable"
        if found:
            matches.add("fingerprint")
            fingerprint = f"matched USB IDs: {', '.join(sorted(found))}"

    summary["Hardware"] = f"Virtualization: {virtualization}\nLaptop: {laptop}\nFingerprint: {fingerprint}"
    message(console, "OK", summary["Hardware"], "green")
    return matches


def repository_basearch():
    # libzypp derives its native architecture from uname; Brave supports these two.
    architecture = os.uname().machine
    if architecture not in {"x86_64", "aarch64"}:
        raise ValueError(f"cannot safely resolve repository $basearch on {architecture!r}")
    return architecture


def resolved_repository_url(url, variant):
    # Zypper expands $basearch itself; only the nlzOS token needs resolving.
    return REPOSITORY_VARIANT.sub(VARIANT_TARGETS[variant], url)


def normalized_repository_url(url, variant):
    url = resolved_repository_url(url, variant)
    if REPOSITORY_BASEARCH.search(url):
        url = REPOSITORY_BASEARCH.sub(repository_basearch(), url)
    return url.rstrip("/")


def reconcile_repositories(repositories, variant, console, summary):
    if not repositories:
        console.print("No additional repositories configured.")
        summary["Repositories"] = "None configured"
        return

    current = {repo.attrib["alias"]: repo for repo in zypper_repositories()}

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
        if repo.get("gpgcheck") != "1" or not any(
            repo.get(field) == "1" for field in ("repo_gpgcheck", "pkg_gpgcheck")
        ):
            raise ValueError(f"repository {alias!r} does not have GPG checking enabled; review its settings before rerunning")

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


def official_repositories():
    return [
        repo.attrib["alias"]
        for repo in zypper_repositories()
        if repo.get("enabled") == "1"
        and any(OFFICIAL_REPOSITORY.fullmatch(item.text or "") for item in repo.findall("url"))
    ]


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


def install_runtime(variant, console, summary):
    packages = missing_packages(RUNTIME_PACKAGES)
    if not packages:
        summary["Runtime packages"] = "Already installed"
        message(console, "OK", "Runtime packages are already installed.", "green")
        return False

    repositories = official_repositories()
    if not repositories:
        raise ValueError(f"Enable an official {VARIANT_LABELS[variant]} OSS or Update repository "
                         "with GPG checking and rerun nlzOS")
    options = [item for alias in repositories for item in ("--repo", alias)]
    console.print(Text(f"Installing missing runtime packages: {', '.join(packages)}"))
    handoff(console)
    result = subprocess.run([ZYPPER, "--no-refresh", "install", *options, "--name",
                             "--no-force-resolution", "--", *packages])
    if result.returncode not in (0, 102):
        raise ValueError(f"Zypper exited with status {result.returncode}; review the output above")
    remaining = missing_packages(RUNTIME_PACKAGES)
    if remaining:
        raise ValueError(f"Runtime packages are still missing: {', '.join(remaining)}")
    summary["Runtime packages"] = f"Installed: {', '.join(packages)}"
    message(console, "OK", f"Installed runtime packages: {', '.join(packages)}", "green")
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


def run_scripts(directory, active_profiles, console, summary):
    scripts = sorted(entry for entry in directory.iterdir() if entry.suffix == ".sh" and entry.is_file())
    if not scripts:
        console.print("No shell scripts to run.")
        summary["Scripts"] = "None found"
        return

    environment = {**os.environ, "INSTALLER_ACTIVE_PROFILES": " ".join(active_profiles)}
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
    """Return the schema version 1 document of a validated configuration.

    The caller's profile override is deliberately not read; its consumer owns it.
    """
    _, _, profiles, defaults, _, _, _ = load_config(path, None)
    return {
        "schema": 1,
        "default_profiles": list(defaults),
        "profiles": {
            name: {"packages": list(profile["packages"]), "detection": profile.get("detection", "")}
            for name, profile in profiles.items()
        },
    }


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

    load_rich()
    plain = bool(os.environ.get("NO_COLOR")) or os.environ.get("TERM") == "dumb"
    console = Console(no_color=plain, color_system=None if plain else "auto")
    errors = Console(stderr=True, no_color=plain, color_system=None if plain else "auto")
    summary = dict.fromkeys((
        "System", "Repository refresh", "Distribution upgrade", "Runtime packages", "Reboot",
        "Repositories", "Hardware", "Active profiles", "Profile packages",
        "Scripts", "User applications", "User dotfiles",
    ), "Not reached")

    stage_number = 0
    def heading(stage):
        nonlocal stage_number
        stage_number += 1
        console.print()
        console.rule(Text(f"SETUP {stage_number:02d} | {stage}", style="bold cyan"), style="magenta", characters="-")

    def stopped(stage, error, code=1):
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
        variant = detect_system(console, summary)
    except subprocess.CalledProcessError as error:
        return stopped("System detection", f"Zypper exited with status {error.returncode}. Review its output.")
    except (OSError, ValueError, ElementTree.ParseError) as error:
        return stopped("System detection", error)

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

    heading("Runtime packages")
    try:
        reboot_needed = install_runtime(variant, console, summary) or reboot_needed
    except subprocess.CalledProcessError as error:
        return stopped("Runtime packages", f"Zypper exited with status {error.returncode}. Review its output.")
    except (OSError, ValueError, ElementTree.ParseError) as error:
        return stopped("Runtime packages", error)

    heading("Reboot check")
    try:
        check_reboot(console, summary, reboot_needed)
    except (OSError, ValueError) as error:
        return stopped("Reboot check", error)

    heading("Configuration")
    try:
        path = (args.config or DEFAULT_CONFIG).resolve()
        overrides = caller_overlay()
        script_directory, repositories, profiles, defaults, usb_ids, dotfiles_repo, apps = load_config(
            path, overrides)
    except (OSError, ValueError, RuntimeError) as error:
        return stopped("Configuration", f"could not load {args.config or DEFAULT_CONFIG}: {error}", 2)

    message(console, "OK", f"Configuration loaded: {path}", "green")
    if overrides:
        message(console, "OK", f"Profile override: {overrides}", "green")
    message(console, "PATH", f"Script directory: {script_directory}")
    heading("Repositories")
    summary["Repositories"] = "No changes confirmed"
    try:
        reconcile_repositories(repositories, variant, console, summary)
    except subprocess.CalledProcessError as error:
        return stopped("Repository management", f"Zypper exited with status {error.returncode}. Review its output.")
    except (OSError, ValueError, ElementTree.ParseError, KeyError) as error:
        return stopped("Repository management", error)

    heading("Hardware and profiles")
    summary["Hardware"] = "Detection incomplete"
    try:
        animate = console.is_terminal and not plain and console.encoding.lower().replace("-", "") == "utf8" and os.environ.get("TERM") != "linux"
        with console.status("Checking hardware...", spinner="line", spinner_style="magenta") if animate else nullcontext():
            hardware = detect_hardware(usb_ids, console, summary)
    except (OSError, ValueError) as error:
        return stopped("Hardware detection", error)
    automatic = [name for name, profile in profiles.items() if profile.get("detection") in hardware]
    active_profiles = list(dict.fromkeys([*defaults, *automatic]))
    summary["Active profiles"] = ", ".join(active_profiles) or "None"
    message(console, "PROFILES", summary["Active profiles"])
    bundled_script_directory = DEFAULT_CONFIG.parent / "scripts"
    desktop_script = bundled_script_directory / "03_desktop.sh"
    if "desktop" in active_profiles and script_directory == bundled_script_directory and desktop_script.is_file():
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
        install_profiles(profiles, active_profiles, console, summary)
    except subprocess.CalledProcessError as error:
        detail = (error.stderr or "").strip() or "Review the transaction output."
        return stopped("Package management", f"Zypper exited with status {error.returncode}. {detail}")
    except (OSError, ValueError) as error:
        return stopped("Package management", error)

    heading("Shell scripts")
    summary["Scripts"] = "None completed"
    try:
        run_scripts(script_directory, active_profiles, console, summary)
    except (OSError, ValueError) as error:
        return stopped("Script execution", error)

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

    show_summary(console, summary, "Installation complete with warnings" if flatpak_warning else "Installation complete", "bold yellow" if flatpak_warning else "bold magenta")
    return 0


if __name__ == "__main__":
    sys.exit(main())
