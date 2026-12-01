"""Seed the packaged DMS default before its first session."""

import json
import os
from pathlib import Path
import tempfile


def _publish_once(target: Path, content: bytes) -> bool:
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        staged = Path(temp) / target.name
        staged.write_bytes(content)
        try:
            os.link(staged, target)
        except FileExistsError:
            return False
    return True


def seed_wallpaper(asset: Path, config_home: Path, state_home: Path, data_home: Path) -> bool:
    """Leave existing DMS state and config entirely under DMS ownership."""
    state = state_home / "dms"
    if os.path.lexists(config_home / "dms") or os.path.lexists(state):
        return False
    content = asset.read_bytes()
    wallpaper = data_home / "nlzOS/wallpapers/start-dark.webp"
    wallpaper.parent.mkdir(parents=True, exist_ok=True)
    if not _publish_once(wallpaper, content) and (
            wallpaper.is_symlink() or not wallpaper.is_file() or wallpaper.read_bytes() != content):
        raise OSError(f"Existing wallpaper needs review: {wallpaper}")
    try:
        state.mkdir(mode=0o700, parents=True, exist_ok=False)
    except FileExistsError:
        return False
    # DMS 2.1.2 reads this minimal version-7 session from XDG_STATE_HOME.
    return _publish_once(state / "session.json", (json.dumps({
        "configVersion": 7,
        "wallpaperPath": str(wallpaper),
    }) + "\n").encode())