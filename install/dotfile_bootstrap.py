"""Render, back up and apply selected first-run chezmoi targets.

The installer must provide a persistent bootstrap ID and verified prerequisites
before invoking the application helper.
"""

from contextlib import ExitStack
import os
import hashlib
from pathlib import Path
import re
import stat
import subprocess
import tempfile
from types import SimpleNamespace
from typing import Callable

try:
    from .dotfile_backup import BackupError, BackupResult, backup_rendered_targets
    from .components import ComponentError, ComponentManifest, select_component_targets
    from .bootstrap_state import locked_bootstrap
except ImportError:  # Direct execution from the install/ entry point.
    from dotfile_backup import BackupError, BackupResult, backup_rendered_targets
    from components import ComponentError, ComponentManifest, select_component_targets
    from bootstrap_state import locked_bootstrap


def verify_dotfiles_checkout(source: Path, expected_revision: str, *, run: Callable = subprocess.run) -> None:
    """Require the exact clean Git checkout resolved for this transaction."""
    if (not source.is_absolute() or not source.is_dir() or
            not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", expected_revision)):
        raise BackupError("Dotfiles source and full expected Git revision are required.")
    try:
        def git(*args):
            return run(("git", "-C", str(source), *args), capture_output=True,
                       text=True, timeout=15, check=False)
        root = git("rev-parse", "--show-toplevel")
        if root.returncode != 0 or Path(root.stdout.strip()).resolve() != source.resolve():
            raise BackupError("Dotfiles source is not the root of a Git checkout.")
        head = git("rev-parse", "--verify", "HEAD^{commit}")
        if head.returncode != 0 or head.stdout.strip() != expected_revision:
            raise BackupError("Dotfiles checkout does not match the bound Git revision.")
        status = git("status", "--porcelain=v1", "--untracked-files=all")
        if status.returncode != 0 or status.stdout:
            raise BackupError("Dotfiles checkout contains uncommitted changes or cannot be inspected.")
    except BackupError:
        raise
    except (OSError, subprocess.SubprocessError, UnicodeError) as exc:
        raise BackupError(f"Cannot verify the dotfiles checkout: {exc}") from exc


def _ensure_target_parents(home: Path, targets: tuple[Path, ...]) -> None:
    """Create only missing ordinary parent directories for chezmoi targets."""
    if not home.is_absolute() or home.is_symlink() or not home.is_dir():
        raise BackupError("The dotfile destination home is missing or unsafe.")
    for target in targets:
        if target.is_absolute() or not target.parts or ".." in target.parts:
            raise BackupError(f"Invalid dotfile target: {target}.")
        parent = home
        for part in target.parts[:-1]:
            parent = parent / part
            try:
                info = parent.lstat()
            except FileNotFoundError:
                parent.mkdir(mode=0o755)
                info = parent.lstat()
            if not parent.is_dir() or parent.is_symlink():
                raise BackupError(f"Dotfile target parent is not a real directory: {parent}.")


def prepare_dotfile_backups(source: Path, home: Path, backup_root: Path,
                            targets: tuple[Path, ...], *, expected_revision: str,
                            report: Callable[[str], None] = print,
                            run: Callable = subprocess.run) -> tuple[BackupResult, ...]:
    """Render selected source entries in isolation and back up differences."""
    if not source.is_absolute() or not source.is_dir() or not home.is_absolute() or not backup_root.is_absolute():
        raise BackupError("Source, home and backup paths must be absolute and the source must exist.")
    if not targets or len(set(targets)) != len(targets):
        raise BackupError("At least one unique dotfile target is required.")
    for target in targets:
        if target.is_absolute() or not target.parts or ".." in target.parts:
            raise BackupError(f"Invalid dotfile target: {target}.")
    verify_dotfiles_checkout(source, expected_revision, run=run)
    try:
        with tempfile.TemporaryDirectory(prefix="nlzos-dotfiles-render-") as directory:
            root = Path(directory)
            stage = root / "home"
            stage.mkdir(mode=0o700)
            for target in targets:
                (stage / target).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            config = root / "chezmoi.toml"
            config.write_text("", encoding="utf-8")
            environment = dict(os.environ, XDG_CONFIG_HOME=str(root / "config"),
                               XDG_CACHE_HOME=str(root / "cache"), XDG_STATE_HOME=str(root / "state"),
                               NLZOS_DESKTOP="1", NLZOS_PERSONAL_TOOLS="1")
            command = [
                "chezmoi", "--source", str(source), "--destination", str(stage),
                "--config", str(config), "--cache", str(root / "cache"),
                "--refresh-externals=never", "apply", "--exclude=scripts,encrypted", "--",
                *(str(stage / target) for target in targets),
            ]
            result = run(command, env=environment, capture_output=True, text=True, timeout=60, check=False)
            if result.returncode != 0:
                raise BackupError(f"Cannot render dotfiles: {result.stderr.strip() or result.stdout.strip()}")
            verify_dotfiles_checkout(source, expected_revision, run=run)
            return backup_rendered_targets(home, stage, backup_root, targets, report=report)
    except BackupError:
        raise
    except (OSError, subprocess.SubprocessError, UnicodeError) as exc:
        raise BackupError(f"Cannot prepare dotfile backups: {exc}") from exc


def prepare_component_backups(manifest: ComponentManifest, profiles: set[str], query: Callable,
                              source: Path, home: Path, config_home: Path, backup_root: Path,
                              *, expected_revision: str, include_personal_tools: bool = False,
                              report: Callable[[str], None] = print) -> tuple[BackupResult, ...]:
    """Select package-ready components and prepare backups for one bootstrap."""
    if config_home != home / ".config":
        raise BackupError("A custom XDG_CONFIG_HOME requires additional target mapping before bootstrap.")
    try:
        targets = select_component_targets(manifest, profiles, query,
                                           include_personal_tools=include_personal_tools)
    except ComponentError as exc:
        raise BackupError(str(exc)) from exc
    return prepare_dotfile_backups(source, home, backup_root, targets,
                                   expected_revision=expected_revision, report=report)


def apply_initial_components(manifest: ComponentManifest, profiles: set[str], query: Callable,
                             source: Path, home: Path, config_home: Path, backup_root: Path,
                             *, expected_revision: str, include_personal_tools: bool = False,
                              report: Callable[[str], None] = print, reapply: bool = False) -> tuple[Path, ...]:
    """Apply selected first-run files only after backing up every conflict.

    The caller must reuse the same backup_root for every retry and record
    completion only after the rest of the user-config module is verified.
    """
    if config_home != home / ".config":
        raise BackupError("A custom XDG_CONFIG_HOME requires additional target mapping before bootstrap.")
    if not source.is_absolute() or not home.is_absolute() or not home.is_dir() or not backup_root.is_absolute():
        raise BackupError("Source, existing home and backup paths must be absolute.")
    try:
        targets = select_component_targets(manifest, profiles, query,
                                           include_personal_tools=include_personal_tools)
    except ComponentError as exc:
        raise BackupError(str(exc)) from exc
    if not targets:
        raise BackupError("No managed dotfiles were selected.")
    verify_dotfiles_checkout(source, expected_revision)
    try:
        with tempfile.TemporaryDirectory(prefix="nlzos-dotfiles-apply-") as directory:
            root = Path(directory)
            stage = root / "stage"
            stage.mkdir(mode=0o700)
            for target in targets:
                (stage / target).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            config = root / "chezmoi.toml"
            config.write_text("", encoding="utf-8")
            env = dict(os.environ, XDG_CONFIG_HOME=str(root / "config"),
                       XDG_CACHE_HOME=str(root / "cache"), XDG_STATE_HOME=str(root / "state"),
                       NLZOS_DESKTOP="1", NLZOS_PERSONAL_TOOLS="1")

            def command(destination: Path, operation: str, *args: str):
                argv = ["chezmoi", "--source", str(source), "--destination", str(destination),
                        "--config", str(config), "--cache", str(root / "cache"),
                        "--persistent-state", str(root / "chezmoi-state.boltdb"),
                        "--refresh-externals=never", "--force", operation, *args]
                return subprocess.run(argv, env=env, capture_output=True, timeout=60, check=False)

            report("Rendering selected dotfiles in a temporary directory…")
            rendered = command(stage, "apply", "--exclude=scripts,encrypted", "--",
                               *(str(stage / target) for target in targets))
            if rendered.returncode:
                raise BackupError(f"Cannot render dotfiles: {rendered.stderr.decode(errors='replace').strip()}")
            # Render with the real destination context too. This detects templates
            # whose output depends on the temporary destination directory.
            for target in targets:
                path = stage / target
                if path.is_symlink() or not path.is_file():
                    raise BackupError(f"Rendered target is not a regular file: {target}.")
                expected = command(home, "cat", "--", str(home / target))
                if expected.returncode or expected.stdout != path.read_bytes():
                    raise BackupError(f"Dotfile output differs between staging and destination: {target}.")
            verify_dotfiles_checkout(source, expected_revision)
            backup_rendered_targets(home, stage, backup_root, targets, report=report)
            # Repeat the comparison immediately before applying. An edit made
            # during backup is either backed up or stops on an existing conflict.
            backup_rendered_targets(home, stage, backup_root, targets, report=lambda _: None)
            _ensure_target_parents(home, targets)
            verify_dotfiles_checkout(source, expected_revision)
            applied = command(home, "apply", "--exclude=scripts,encrypted", "--",
                              *(str(home / target) for target in targets))
            if applied.returncode:
                raise BackupError(f"Dotfile application failed; some targets may have changed. Backups: {backup_root}. "
                                  f"{applied.stderr.decode(errors='replace').strip()}")
            for target in targets:
                actual = home / target
                expected = stage / target
                if (actual.is_symlink() or not actual.is_file() or actual.stat().st_uid != os.getuid() or
                        actual.read_bytes() != expected.read_bytes() or
                        stat.S_IMODE(actual.stat().st_mode) != stat.S_IMODE(expected.stat().st_mode)):
                    raise BackupError(f"Dotfile verification failed after application: {actual}. Backups: {backup_root}.")
            verify_dotfiles_checkout(source, expected_revision)
            return targets
    except BackupError:
        raise
    except (OSError, subprocess.SubprocessError, UnicodeError) as exc:
        raise BackupError(f"Cannot apply dotfiles; check targets and backups at {backup_root}: {exc}") from exc


def run_initial_bootstrap(manifest: ComponentManifest, profiles: set[str], query: Callable,
                          source: Path | Callable, home: Path, config_home: Path, state_dir: Path,
                          user: str, *, expected_revision: str | None = None, include_personal_tools: bool = False,
                          report: Callable[[str], None] = print, reapply: bool = False) -> str:
    """Perform one locked first bootstrap, or report its earlier completion."""
    if manifest.status != "ready" or not profiles.issubset(manifest.profiles):
        raise BackupError("Component manifest or selected profiles are not ready for bootstrap.")
    try:
        targets = select_component_targets(manifest, profiles, lambda _: SimpleNamespace(state="installed"),
                                           include_personal_tools=include_personal_tools)
    except ComponentError as exc:
        raise BackupError(str(exc)) from exc
    selection = hashlib.sha256("\n".join(sorted(map(str, targets))).encode("utf-8")).hexdigest()
    with ExitStack() as stack:
        checkout = source

        def resolve_revision(resume_revision):
            nonlocal checkout
            checkout, revision = stack.enter_context(source(resume_revision))
            return revision

        revision_input = resolve_revision if callable(source) else expected_revision
        state = stack.enter_context(locked_bootstrap(state_dir, user, revision_input, profiles,
                                                     selection, reapply=reapply))
        if state.complete:
            return "already-complete"
        revision = state.record["revision"]
        report(f"Applying dotfiles commit {revision}.")
        backup_root = state_dir / "backups" / state.bootstrap_id
        apply_initial_components(manifest, profiles, query, checkout, home, config_home, backup_root,
                                 expected_revision=revision, include_personal_tools=include_personal_tools,
                                 report=report, reapply=reapply)
        state.mark_complete()
        return "complete"
