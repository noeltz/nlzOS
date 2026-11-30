"""A source is accepted only when both keys and metadata match the binding."""

from types import SimpleNamespace
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from install.evidence import CommandResult
from install.source_verify import primary_fingerprint, valid_signature_status, verify_source


FINGERPRINT = "0AB84258D6548122BBE6231F4691CFF5A73F311C"
OTHER = "A" * 40
KEY = f"pub:-:4096:1:keyid:0:0::::::sc:\nfpr:::::::::{FINGERPRINT}:\n"
VALID = f"[GNUPG:] GOODSIG 4691CFF5A73F311C Example\n[GNUPG:] VALIDSIG {FINGERPRINT} 2026-11-30 1 0 4 0 1 8 00 {FINGERPRINT}\n"


class SourceVerificationTests(unittest.TestCase):
    def setUp(self):
        self.source = SimpleNamespace(name="dux-dms", base_url="https://example.invalid/repo", reference_url="https://example.invalid/key", fingerprint=FINGERPRINT)

    def test_brave_accepts_only_confirmed_metadata_signer(self):
        self.source.name = "brave-origin"
        self.source.base_url = "https://brave-browser-rpm-release.s3.brave.com/$basearch"
        self.source.reference_url = "https://brave.com/signing-keys/"
        extra = KEY.replace(FINGERPRINT, OTHER)
        def runner(signature=VALID, key=extra + KEY):
            def run(command):
                if command[0] == "curl":
                    self.assertNotIn("$basearch", command[-1])
                    return CommandResult(0, "")
                if "--show-keys" in command:
                    return CommandResult(0, key)
                if "--verify" in command:
                    return CommandResult(0, signature)
                return CommandResult(0, "")
            return run
        verified = verify_source(self.source, runner(), host_confirmed=True)
        self.assertTrue(verified.fingerprint_matches)
        self.assertTrue(verified.metadata_signature_valid)
        wrong_signer = verify_source(self.source, runner(signature=VALID.replace(FINGERPRINT, OTHER)), host_confirmed=True)
        self.assertFalse(wrong_signer.metadata_signature_valid)
        expired = verify_source(self.source, runner(key=KEY.replace("pub:-:", "pub:e:")), host_confirmed=True)
        self.assertFalse(expired.fingerprint_matches)
        duplicate = verify_source(self.source, runner(key=KEY + KEY), host_confirmed=True)
        self.assertFalse(duplicate.fingerprint_matches)
        duplicate_expired = verify_source(self.source, runner(key=KEY + KEY.replace("pub:-:", "pub:e:")), host_confirmed=True)
        self.assertFalse(duplicate_expired.fingerprint_matches)

    def runner(self, *, reference=KEY, signature=VALID, bad_download=False):
        def run(command):
            if command[0] == "curl":
                return CommandResult(22 if bad_download else 0, "")
            if "--show-keys" in command:
                return CommandResult(0, reference if command[-1].endswith("reference.key") else KEY)
            if "--verify" in command:
                return CommandResult(0, signature)
            return CommandResult(0, "")
        return run

    def test_key_and_valid_signature(self):
        self.assertEqual(primary_fingerprint(KEY), FINGERPRINT)
        self.assertTrue(valid_signature_status(VALID, FINGERPRINT))
        result = verify_source(self.source, self.runner(), host_confirmed=True)
        self.assertTrue(result.fingerprint_matches)
        self.assertTrue(result.metadata_signature_valid)

    def test_unknown_changed_expired_or_ambiguous_keys_never_verify(self):
        self.assertIsNone(primary_fingerprint(KEY + KEY))
        self.assertIsNone(primary_fingerprint(KEY.replace("pub:-:", "pub:e:")))
        mismatch = verify_source(self.source, self.runner(reference=KEY.replace(FINGERPRINT, OTHER)), host_confirmed=True)
        self.assertFalse(mismatch.fingerprint_matches)
        self.assertIsNone(mismatch.metadata_signature_valid)
        self.assertIn(OTHER, mismatch.detail)
        self.assertIn(FINGERPRINT, mismatch.detail)
        self.assertIsNone(verify_source(self.source, self.runner(bad_download=True), host_confirmed=True).fingerprint_matches)
        self.assertIsNone(verify_source(self.source, self.runner(), host_confirmed=False).fingerprint_matches)

    @unittest.skipUnless(shutil.which("gpg") and Path("/usr/lib/rpm/gnupg/keys").is_dir(), "installed RPM public keys unavailable")
    def test_primary_fingerprint_parses_real_gpg_output(self):
        keys = sorted(Path("/usr/lib/rpm/gnupg/keys").glob("*.asc"))
        if not keys:
            self.skipTest("no installed RPM public keys")
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                ["gpg", "--batch", "--no-options", "--homedir", directory,
                 "--with-colons", "--show-keys", str(keys[0])],
                capture_output=True, text=True, check=True,
            )
        self.assertRegex(primary_fingerprint(result.stdout), r"^[0-9A-F]{40}$")

    def test_invalid_revoked_or_wrong_signatures_are_rejected(self):
        self.assertFalse(valid_signature_status(VALID + "[GNUPG:] EXPKEYSIG id signer\n", FINGERPRINT))
        self.assertFalse(valid_signature_status(VALID.replace(FINGERPRINT, OTHER), FINGERPRINT))
        invalid = verify_source(self.source, self.runner(signature="[GNUPG:] BADSIG id signer\n"), host_confirmed=True)
        self.assertTrue(invalid.fingerprint_matches)
        self.assertFalse(invalid.metadata_signature_valid)


if __name__ == "__main__":
    unittest.main()
