"""User configuration module orchestration for the initial dotfile bootstrap."""

from pathlib import Path
import shutil
import subprocess
from typing import Callable

try:
    from .bootstrap_state import BootstrapStateError
    from .components import ComponentManifest
    from .dotfile_backup import BackupError
    from .dotfile_binding import DotfileBinding
    from .dotfile_bootstrap import run_initial_bootstrap
    from .dotfile_bootstrap import verify_dotfiles_checkout
except ImportError:  # Direct execution from the install/ entry point.
    from bootstrap_state import BootstrapStateError
    from components import ComponentManifest
    from dotfile_backup import BackupError
    from dotfile_binding import DotfileBinding
    from dotfile_bootstrap import run_initial_bootstrap
    from dotfile_bootstrap import verify_dotfiles_checkout


class UserConfigError(RuntimeError):
    pass


def prepare_dotfiles_source(repository: str, revision: str, destination: Path,
                            project_root: Path) -> Path:
    """Use the adjacent reviewed checkout or safely advance the managed checkout."""
    local = project_root.parent / "dotfiles"
    for candidate in (local, destination):
        if candidate.is_dir():
            try:
                verify_dotfiles_checkout(candidate, revision)
                return candidate
            except BackupError:
                if candidate == destination:
                    git = shutil.which("git")
                    if not git:
                        raise UserConfigError("Git is required to update the bound dotfiles revision.")
                    def run(*args, timeout=15):
                        return subprocess.run((git, "-C", str(candidate), *args),
                                              capture_output=True, text=True,
                                              timeout=timeout, check=False)
                    origin = run("remote", "get-url", "origin")
                    status = run("status", "--porcelain=v1", "--untracked-files=all")
                    if (origin.returncode != 0 or origin.stdout.strip() != repository or
                            status.returncode != 0 or status.stdout):
                        raise UserConfigError(
                            f"The existing chezmoi checkout is not clean or does not match {repository}: {candidate}.")
                    print(f"Updating managed dotfiles source to {revision[:12]}…", flush=True)
                    fetched = run("fetch", "--no-tags", "origin", revision, timeout=120)
                    if fetched.returncode != 0:
                        raise UserConfigError(fetched.stderr.strip() or "Could not fetch the pinned dotfiles revision.")
                    checked_out = run("checkout", "--detach", revision)
                    if checked_out.returncode != 0:
                        raise UserConfigError(checked_out.stderr.strip() or "Could not select the pinned dotfiles revision.")
                    try:
                        verify_dotfiles_checkout(candidate, revision)
                    except BackupError as exc:
                        raise UserConfigError(str(exc)) from exc
                    return candidate
    if destination.exists():
        raise UserConfigError(f"Refusing to replace existing chezmoi data: {destination}.")
    git = shutil.which("git")
    if not git:
        raise UserConfigError("Git is required to fetch the bound dotfiles revision.")
    try:
        cloned = subprocess.run((git, "clone", "--no-checkout", repository, str(destination)),
                                capture_output=True, text=True, timeout=120, check=False)
        if cloned.returncode:
            raise UserConfigError(cloned.stderr.strip() or "Could not clone the dotfiles repository.")
        checked_out = subprocess.run((git, "-C", str(destination), "checkout", "--detach", revision),
                                     capture_output=True, text=True, timeout=60, check=False)
        if checked_out.returncode:
            raise UserConfigError(checked_out.stderr.strip() or "The pinned dotfiles commit is unavailable remotely.")
        verify_dotfiles_checkout(destination, revision)
        return destination
    except UserConfigError:
        raise
    except (OSError, subprocess.SubprocessError) as exc:
        raise UserConfigError(f"Could not prepare the dotfiles checkout: {exc}") from exc


def run_user_config(*, user: str, home: Path, config_home: Path, state_home: Path,
                    source: Path, binding: DotfileBinding, components: ComponentManifest,
                    profiles: set[str], query: Callable, packages_verified: bool,
                    include_personal_tools: bool = False, reapply: bool = False) -> str:
    """Apply the first bound checkout after package and component prerequisites."""
    if type(packages_verified) is not bool or not packages_verified:
        raise UserConfigError("Package module prerequisites have not been verified.")
    if type(include_personal_tools) is not bool:
        raise UserConfigError("Personal-tool selection must be a boolean.")
    if type(reapply) is not bool:
        raise UserConfigError("Reapply selection must be a boolean.")
    if binding.status != "ready":
        raise UserConfigError("The dotfiles source revision is not yet bound.")
    if components.status != "ready":
        raise UserConfigError("The component manifest is incomplete.")
    if not all(path.is_absolute() for path in (home, config_home, state_home, source)):
        raise UserConfigError("User configuration paths must be absolute.")
    try:
        result = run_initial_bootstrap(
            components, profiles, query, source, home, config_home, state_home / "nlz", user,
            expected_revision=binding.revision, include_personal_tools=include_personal_tools, reapply=reapply,
        )
    except (BackupError, BootstrapStateError) as exc:
        raise UserConfigError(str(exc)) from exc
    if result == "already-complete":
        return result
    return result
