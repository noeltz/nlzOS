"""Persistent, locked state for the first user dotfile bootstrap."""

from contextlib import contextmanager
from dataclasses import dataclass
import fcntl
import json
import os
from pathlib import Path
import re
import tempfile
import uuid


class BootstrapStateError(RuntimeError):
    pass


@dataclass
class BootstrapState:
    path: Path
    record: dict

    @property
    def complete(self) -> bool:
        return self.record["status"] == "complete"

    @property
    def bootstrap_id(self) -> str:
        return self.record["bootstrap_id"]

    def mark_complete(self) -> None:
        if not self.complete:
            updated = dict(self.record, status="complete")
            _write_state(self.path, updated)
            self.record = updated


def _write_state(path: Path, record: dict) -> None:
    temp_path = None
    try:
        fd, temp = tempfile.mkstemp(prefix=".bootstrap-", dir=path.parent)
        temp_path = Path(temp)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(record, stream, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_path, path)
        temp_path = None
        dirfd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(dirfd)
        finally:
            os.close(dirfd)
    except OSError as exc:
        raise BootstrapStateError(f"Cannot save dotfile bootstrap state: {exc}") from exc
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def _read_state(path: Path) -> dict:
    try:
        if path.is_symlink():
            raise BootstrapStateError("Dotfile bootstrap state must not be a symlink.")
        data = json.loads(path.read_text(encoding="utf-8"))
    except BootstrapStateError:
        raise
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BootstrapStateError(f"Cannot read dotfile bootstrap state: {exc}") from exc
    if (not isinstance(data, dict) or set(data) != {"version", "bootstrap_id", "user", "revision", "profiles", "status"}
            or type(data["version"]) is not int or data["version"] != 1
            or not isinstance(data["bootstrap_id"], str) or not re.fullmatch(r"[0-9a-f]{32}", data["bootstrap_id"])
            or not isinstance(data["user"], str) or not data["user"]
            or not isinstance(data["revision"], str) or not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", data["revision"])
            or not isinstance(data["profiles"], list) or any(not isinstance(p, str) for p in data["profiles"])
            or data["profiles"] != sorted(set(data["profiles"])) or data["status"] not in ("pending", "complete")):
        raise BootstrapStateError("Invalid dotfile bootstrap state.")
    return data


@contextmanager
def locked_bootstrap(state_dir: Path, user: str, revision: str, profiles: set[str]):
    """Open a revision journal; retries retain their backup ID, newer commits get a fresh one."""
    if (not state_dir.is_absolute() or not isinstance(user, str) or not user or
            not isinstance(revision, str) or not re.fullmatch(r"(?:[0-9a-f]{40}|[0-9a-f]{64})", revision) or
            not isinstance(profiles, set) or any(not isinstance(p, str) or not re.fullmatch(r"[a-z][a-z0-9-]*", p) for p in profiles)):
        raise BootstrapStateError("Invalid dotfile bootstrap identity or profiles.")
    lock_fd = None
    try:
        state_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        if state_dir.is_symlink() or not state_dir.is_dir():
            raise BootstrapStateError("Invalid dotfile state directory.")
        os.chmod(state_dir, 0o700)
        lock_fd = os.open(state_dir / "dotfile-bootstrap.lock", os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        try:
            fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise BootstrapStateError("Another dotfile bootstrap is running.") from exc
        path = state_dir / "dotfile-bootstrap.json"
        if os.path.lexists(path):
            record = _read_state(path)
            if record["user"] != user:
                raise BootstrapStateError("Dotfile bootstrap state belongs to another user.")
            if record["status"] == "pending" and (record["revision"] != revision or record["profiles"] != sorted(profiles)):
                raise BootstrapStateError("Resume the pending bootstrap with its original revision and profiles.")
            if record["status"] == "complete" and (record["revision"] != revision or record["profiles"] != sorted(profiles)):
                record = {"version": 1, "bootstrap_id": uuid.uuid4().hex, "user": user,
                          "revision": revision, "profiles": sorted(profiles), "status": "pending"}
                _write_state(path, record)
        else:
            record = {"version": 1, "bootstrap_id": uuid.uuid4().hex, "user": user,
                      "revision": revision, "profiles": sorted(profiles), "status": "pending"}
            _write_state(path, record)
        yield BootstrapState(path, record)
    except BootstrapStateError:
        raise
    except OSError as exc:
        raise BootstrapStateError(f"Cannot lock dotfile bootstrap: {exc}") from exc
    finally:
        if lock_fd is not None:
            os.close(lock_fd)
