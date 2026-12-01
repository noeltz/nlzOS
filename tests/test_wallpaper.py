import hashlib
import json
from pathlib import Path
import tempfile
import tomllib
import unittest

from install.wallpaper import seed_wallpaper


ROOT = Path(__file__).resolve().parents[1]
ASSET = ROOT / "assets/start-dark.webp"


class WallpaperTests(unittest.TestCase):
    def test_seed_uses_verified_asset_and_never_replaces_session(self):
        entries = tomllib.loads((ROOT / "assets/manifest.toml").read_text())["assets"]
        entry = next(item for item in entries if ROOT / item["path"] == ASSET)
        self.assertEqual(hashlib.sha256(ASSET.read_bytes()).hexdigest(), entry["sha256"])
        with tempfile.TemporaryDirectory() as directory:
            config, state, data = (Path(directory) / name for name in ("config", "state", "data"))
            self.assertTrue(seed_wallpaper(ASSET, config, state, data))
            session = state / "dms/session.json"
            wallpaper = Path(json.loads(session.read_text())["wallpaperPath"])
            self.assertEqual(wallpaper.read_bytes(), ASSET.read_bytes())
            session.write_text('{"wallpaperPath":"my-choice.webp"}')
            self.assertFalse(seed_wallpaper(ASSET, config, state, data))
            self.assertEqual(session.read_text(), '{"wallpaperPath":"my-choice.webp"}')

    def test_existing_dms_config_skips_even_without_session(self):
        with tempfile.TemporaryDirectory() as directory:
            config, state, data = (Path(directory) / name for name in ("config", "state", "data"))
            (config / "dms").mkdir(parents=True)
            self.assertFalse(seed_wallpaper(ASSET, config, state, data))
            self.assertFalse(state.exists())
            self.assertFalse(data.exists())