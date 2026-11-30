"""Back up conflicting first-run dotfiles before a caller replaces them.

The caller chooses a persistent bootstrap ID and applies the files only after
every conflict is backed up. This module does not write to target files.
"""

from dataclasses import dataclass
import os
from pathlib import Path
import shutil
import stat


class BackupError(RuntimeError):
    pass


@dataclass(frozen=True)
class BackupResult:
    state: str  # missing, unchanged, backed-up, or already-backed-up
    backup: Path | None = None


def _same_entry(first: Path, second: Path) -> bool:
    first_stat, second_stat = first.lstat(), second.lstat()
    if (stat.S_IMODE(first_stat.st_mode), first_stat.st_uid, first_stat.st_gid, first_stat.st_mtime_ns) != (
            stat.S_IMODE(second_stat.st_mode), second_stat.st_uid, second_stat.st_gid, second_stat.st_mtime_ns):
        return False
    if stat.S_ISLNK(first_stat.st_mode) and stat.S_ISLNK(second_stat.st_mode):
        return os.readlink(first) == os.readlink(second)
    if stat.S_ISREG(first_stat.st_mode) and stat.S_ISREG(second_stat.st_mode):
        if first_stat.st_size != second_stat.st_size:
            return False
        with first.open("rb") as left, second.open("rb") as right:
            while True:
                a, b = left.read(1024 * 1024), right.read(1024 * 1024)
                if a != b:
                    return False
                if not a:
                    return True
    return False


def backup_before_replace(home: Path, relative_target: Path, desired: bytes, backup_root: Path,
                          *, desired_mode: int | None = None) -> BackupResult:
    """Back up one pre-existing conflicting file or symlink, without overwrites."""
    if not home.is_absolute() or not backup_root.is_absolute() or relative_target.is_absolute():
        raise BackupError("Home and backup paths must be absolute and target must be relative.")
    if not relative_target.parts or any(part in (".", "..") for part in relative_target.parts):
        raise BackupError("Invalid target path.")
    if not isinstance(desired, bytes):
        raise BackupError("Expected file content must be bytes.")
    target = home / relative_target
    backup = backup_root / relative_target
    try:
        if not os.path.lexists(target):
            return BackupResult("missing")
        info = target.lstat()
        if stat.S_ISREG(info.st_mode):
            if target.read_bytes() == desired and (desired_mode is None or stat.S_IMODE(info.st_mode) == desired_mode):
                return BackupResult("unchanged")
        elif not stat.S_ISLNK(info.st_mode):
            raise BackupError(f"Cannot back up non-file target: {target}.")

        backup_root.mkdir(mode=0o700, parents=True, exist_ok=True)
        if backup_root.is_symlink() or not backup_root.is_dir():
            raise BackupError(f"Invalid backup directory: {backup_root}.")
        os.chmod(backup_root, 0o700)
        parent = backup_root
        for part in relative_target.parts[:-1]:
            parent = parent / part
            parent.mkdir(mode=0o700, exist_ok=True)
            if parent.is_symlink() or not parent.is_dir():
                raise BackupError(f"Invalid backup parent: {parent}.")
        if os.path.lexists(backup):
            if not _same_entry(target, backup):
                raise BackupError(f"Existing backup differs from current target: {backup}.")
            return BackupResult("already-backed-up", backup)

        if stat.S_ISLNK(info.st_mode):
            os.symlink(os.readlink(target), backup)
            try:
                shutil.copystat(target, backup, follow_symlinks=False)
                if not _same_entry(target, backup):
                    raise BackupError(f"Could not preserve original link metadata: {target}.")
            except (OSError, NotImplementedError, BackupError):
                backup.unlink(missing_ok=True)
                raise
        else:
            # Exclusive creation ensures an existing original backup is never replaced.
            fd = os.open(backup, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            try:
                with os.fdopen(fd, "wb") as out, target.open("rb") as source:
                    shutil.copyfileobj(source, out)
                    out.flush()
                    os.fsync(out.fileno())
                shutil.copystat(target, backup, follow_symlinks=False)
                if not _same_entry(target, backup):
                    raise BackupError(f"Could not preserve original file metadata: {target}.")
            except BaseException:
                backup.unlink(missing_ok=True)
                raise
        return BackupResult("backed-up", backup)
    except BackupError:
        raise
    except (OSError, ValueError) as exc:
        raise BackupError(f"Could not back up {target}: {exc}") from exc


def backup_rendered_targets(home: Path, staged_home: Path, backup_root: Path,
                            targets: tuple[Path, ...], *, report=print) -> tuple[BackupResult, ...]:
    """Back up every conflicting rendered target before a caller applies any.

    The staged directory must contain regular rendered files. The caller owns
    the persistent bootstrap ID and performs the subsequent chezmoi apply.
    """
    if not staged_home.is_absolute() or len(set(targets)) != len(targets):
        raise BackupError("Staging path must be absolute and targets must be unique.")
    try:
        root = staged_home.resolve(strict=True)
        entries = []
        for relative in targets:
            if relative.is_absolute() or not relative.parts or ".." in relative.parts:
                raise BackupError(f"Invalid staged target: {relative}.")
            staged = staged_home / relative
            if staged.is_symlink() or not staged.is_file() or not staged.resolve(strict=True).is_relative_to(root):
                raise BackupError(f"Rendered target is missing or not a regular staged file: {relative}.")
            entries.append((relative, staged.read_bytes(), stat.S_IMODE(staged.stat().st_mode)))
        results = []
        for relative, desired, desired_mode in entries:
            result = backup_before_replace(home, relative, desired, backup_root, desired_mode=desired_mode)
            if result.backup is not None:
                report(f"Initial dotfile backup: {result.backup}")
            results.append(result)
        return tuple(results)
    except BackupError:
        raise
    except (OSError, ValueError) as exc:
        raise BackupError(f"Cannot prepare rendered dotfile backups: {exc}") from exc
