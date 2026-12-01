"""Prepare the packaged Dux Greeter as the Tumbleweed graphical login."""

from pathlib import Path
import pwd
import shutil
import stat
import subprocess
from typing import Callable


class SystemSetupError(RuntimeError):
    pass


def _run(command: tuple[str, ...], run: Callable) -> subprocess.CompletedProcess:
    return run(command, capture_output=True, text=True, check=False)


def _known_greeter_config(source: Path, existing: Path, backup: Path) -> bool:
    if not existing.is_file() or not backup.is_file():
        return False
    contents = existing.read_bytes()
    if contents == backup.read_bytes():
        return True
    # Exact migration from the original installer-managed greeter Niri config.
    overlay = b"\nhotkey-overlay {\n    skip-at-startup\n}\n"
    desired = source.read_bytes()
    return (source.name == "greeter-niri.kdl" and desired.endswith(overlay)
            and contents == desired[:-len(overlay)])


def _matches_config(target: Path, source: Path) -> bool:
    if target.is_symlink() or not target.is_file():
        return False
    metadata = target.stat()
    return (metadata.st_uid == 0 and stat.S_IMODE(metadata.st_mode) == 0o644
            and target.read_bytes() == source.read_bytes())


def _install_greeter_configs(configs, sudo_path: str, run: Callable) -> None:
    pending = []
    for source, target in configs:
        if target.is_symlink() or (target.exists() and not target.is_file()):
            raise SystemSetupError(f"Refusing to replace a non-regular file at {target}.")
        if _matches_config(target, source):
            continue
        backup = target.with_name(target.name + ".nlzos-original")
        if backup.is_symlink() or (backup.exists() and not backup.is_file()):
            raise SystemSetupError(f"Refusing to use a non-regular backup at {backup}.")
        if target.exists() and backup.exists() and not _known_greeter_config(source, target, backup):
            raise SystemSetupError(f"{target} changed after its nlzOS backup; review it before continuing.")
        pending.append((source, target, backup, target.exists() and not backup.exists()))

    for source, target, backup, needs_backup in pending:
        if needs_backup:
            saved = run((sudo_path, "--", "cp", "-a", "--", str(target), str(backup)), check=False)
            if saved.returncode:
                raise SystemSetupError(f"Could not preserve the existing file {target}.")
        installed = run((sudo_path, "--", "install", "-D", "-o", "root", "-g", "root",
                         "-m", "0644", str(source), str(target)), check=False)
        if installed.returncode:
            raise SystemSetupError(f"Could not install {target}.")
        if not _matches_config(target, source):
            raise SystemSetupError(f"Installed configuration did not verify: {target}.")


def prepare_greetd(project_root: Path, *, terminal: bool,
                   run: Callable = subprocess.run, sudo: str | None = None) -> str:
    """Install reviewed configs with one-time backups and enable greetd.

    The service is enabled for the next boot but never started by this helper.
    The installer offers an explicit start prompt after all setup has passed.
    """
    if not terminal:
        raise SystemSetupError("Greeter setup needs an interactive terminal.")
    sudo_path = sudo or shutil.which("sudo")
    systemctl = shutil.which("systemctl")
    if not sudo_path or not systemctl:
        raise SystemSetupError("The required sudo or systemctl executable is unavailable.")
    config = project_root / "config/system/greetd.toml"
    niri = project_root / "config/system/greeter-niri.kdl"
    if not config.is_file() or not niri.is_file():
        raise SystemSetupError("The packaged Greeter configuration files are missing.")
    niri_bin = shutil.which("niri")
    if not shutil.which("dms-greeter") or not niri_bin:
        raise SystemSetupError("Dux Greeter and Niri must be installed before session setup.")
    validation = _run((niri_bin, "validate", "--config", str(niri)), run)
    if validation.returncode != 0:
        raise SystemSetupError(f"Greeter Niri configuration failed validation: {validation.stderr.strip()}")
    try:
        pwd.getpwnam("greeter")
    except KeyError as exc:
        raise SystemSetupError("The Dux Greeter package has not created its greeter account.") from exc
    pam_policy = next((path for path in (Path("/usr/lib/pam.d/greetd"),
                                        Path("/etc/pam.d/greetd")) if path.is_file()), None)
    if pam_policy is None:
        raise SystemSetupError("The packaged greetd PAM policy is missing from /usr/lib/pam.d and /etc/pam.d.")
    ownership = _run((shutil.which("rpm") or "rpm", "--query", "--file", str(pam_policy)), run)
    if ownership.returncode != 0 or not ownership.stdout.strip().startswith("greetd-"):
        raise SystemSetupError("The greetd PAM policy is not owned by the installed greetd package.")

    active = _run((systemctl, "is-active", "display-manager.service"), run)
    display_enabled = _run((systemctl, "is-enabled", "display-manager.service"), run)
    identity = _run((systemctl, "show", "--property=Id", "--value", "display-manager.service"), run)
    active_name = identity.stdout.strip() if identity.returncode == 0 else ""
    if ((active.returncode == 0 or display_enabled.returncode == 0) and
            active_name not in ("greetd.service", "display-manager.service")):
        raise SystemSetupError(
            f"Another display manager is active ({active_name or 'unknown'}); stop it manually before enabling greetd.")

    _install_greeter_configs(((config, Path("/etc/greetd/config.toml")),
                              (niri, Path("/etc/greetd/niri.kdl"))), sudo_path, run)

    enabled = run((sudo_path, "--", systemctl, "enable", "greetd.service"), check=False)
    if enabled.returncode != 0:
        raise SystemSetupError("systemd could not enable greetd.")
    state = _run((systemctl, "is-enabled", "greetd.service"), run)
    if state.returncode != 0 or state.stdout.strip() not in ("enabled", "enabled-runtime"):
        raise SystemSetupError("greetd did not reach the enabled state.")
    return "greetd is configured and enabled; it has not been started."
