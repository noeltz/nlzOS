"""Verify fingerprint extraction rejects ambiguous public-key input."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
HELPER = ROOT / "scripts" / "source-key-fingerprint.sh"
KEY_DIR = Path("/usr/lib/rpm/gnupg/keys")
KEYS = sorted(KEY_DIR.glob("*.asc")) if KEY_DIR.is_dir() else []


@unittest.skipUnless(shutil.which("gpg") and len(KEYS) >= 2, "two installed RPM public keys are unavailable")
class SourceKeyFingerprintTests(unittest.TestCase):
    def test_single_primary_key_and_multiple_key_rejection(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "gnupg"
            home.mkdir(mode=0o700)
            key_file = Path(directory) / "public.asc"
            key_file.write_bytes(KEYS[0].read_bytes())
            single = subprocess.run(["bash", str(HELPER), str(home), str(key_file)],
                                    capture_output=True, text=True, check=False)
            self.assertEqual(single.returncode, 0)
            self.assertRegex(single.stdout.strip(), r"^[0-9A-F]{40,64}$")
            key_file.write_bytes(KEYS[0].read_bytes() + b"\n" + KEYS[1].read_bytes())
            multiple = subprocess.run(["bash", str(HELPER), str(home), str(key_file)],
                                      capture_output=True, text=True, check=False)
            self.assertNotEqual(multiple.returncode, 0)
            key_file.write_text("not a key", encoding="utf-8")
            invalid = subprocess.run(["bash", str(HELPER), str(home), str(key_file)],
                                     capture_output=True, text=True, check=False)
            self.assertNotEqual(invalid.returncode, 0)


if __name__ == "__main__":
    unittest.main()
