"""User configuration module orchestration for the initial dotfile bootstrap."""

from contextlib import contextmanager
from pathlib import Path
import tempfile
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


@contextmanager
def prepare_dotfiles_source(repository: str, branch: str, destination: Path, resume_revision: str | None = None):
    """Fetch main without modifying any existing sync checkout."""
    def git(*args):
        result = subprocess.run(("git", *map(str, args)), capture_output=True,
                                text=True, timeout=120, check=False)
        if result.returncode:
            raise UserConfigError(result.stderr.strip() or "Cannot prepare dotfiles checkout.")
        return result.stdout.strip()

    try:
        fresh = not destination.exists() and not destination.is_symlink()
        if fresh:
            destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".nlzos-dotfiles-", dir=destination.parent if fresh else None) as temp:
            checkout = Path(temp) / "source"
            git("clone", "--single-branch", "--branch", branch, "--", repository, checkout)
            if resume_revision is not None:
                # A pending transaction must use the same content and backups.
                git("-C", checkout, "merge-base", "--is-ancestor", resume_revision, f"origin/{branch}")
                git("-C", checkout, "reset", "--hard", resume_revision)
            revision = git("-C", checkout, "rev-parse", "HEAD")
            verify_dotfiles_checkout(checkout, revision)
            if fresh:
                checkout.rename(destination)
                checkout = destination
            yield checkout, revision
    except (OSError, subprocess.SubprocessError, BackupError) as exc:
        raise UserConfigError(f"Could not prepare the dotfiles checkout: {exc}") from exc


def run_user_config(*, user: str, home: Path, config_home: Path, state_home: Path,
                    source: Callable, binding: DotfileBinding, components: ComponentManifest,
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
        raise UserConfigError("The dotfiles source branch is not ready.")
    if components.status != "ready":
        raise UserConfigError("The component manifest is incomplete.")
    if not all(path.is_absolute() for path in (home, config_home, state_home)):
        raise UserConfigError("User configuration paths must be absolute.")
    try:
        result = run_initial_bootstrap(
            components, profiles, query, source, home, config_home, state_home / "nlz", user,
            include_personal_tools=include_personal_tools, reapply=reapply,
        )
    except (BackupError, BootstrapStateError) as exc:
        raise UserConfigError(str(exc)) from exc
    if result == "already-complete":
        return result
    return result
