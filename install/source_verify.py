"""Verify approved source metadata in an isolated keyring.

This validates only fetched metadata and its key binding. Package resolution,
RPM signatures and installation are separate steps.
"""

from dataclasses import dataclass
from pathlib import Path
import re
import tempfile
from typing import Callable


@dataclass(frozen=True)
class SourceVerification:
    fingerprint_matches: bool | None
    metadata_signature_valid: bool | None
    detail: str


def primary_fingerprint(colon_output: str) -> str | None:
    """Accept exactly one primary public key and reject revoked/expired keys."""
    keys = []
    awaiting = False
    for line in colon_output.splitlines():
        fields = line.split(":")
        if fields[0] == "pub":
            if len(fields) < 2 or any(flag in fields[1] for flag in "erd"):
                return None
            keys.append(None)
            awaiting = True
        elif fields[0] == "sub":
            awaiting = False
        elif fields[0] == "fpr" and awaiting:
            if len(fields) <= 9 or not re.fullmatch(r"[0-9A-F]{40}", fields[9]):
                return None
            keys[-1] = fields[9]
            awaiting = False
    return keys[0] if len(keys) == 1 and keys[0] else None


def contains_valid_primary_key(colon_output: str, approved: str) -> bool:
    """Require exactly one valid matching primary key in a multi-key file."""
    groups = re.split(r"(?m)(?=^pub:)", colon_output)
    matching = []
    for group in groups:
        if not group.startswith("pub:"):
            continue
        # Inspect the primary fingerprint even when GnuPG marks the key invalid,
        # so a duplicated expired copy cannot hide beside a valid copy.
        lines = group.splitlines()
        first_fingerprint = next((line.split(":")[9] for line in lines[1:]
                                  if line.startswith("fpr:") and len(line.split(":")) > 9), None)
        if first_fingerprint == approved:
            matching.append(group)
    return len(matching) == 1 and primary_fingerprint(matching[0]) == approved


def valid_signature_status(output: str, approved: str) -> bool:
    """Require one valid signature from the confirmed primary key or subkey."""
    status = [line.removeprefix("[GNUPG:] ").split() for line in output.splitlines()
              if line.startswith("[GNUPG:] ")]
    rejected = {"BADSIG", "ERRSIG", "EXPSIG", "EXPKEYSIG", "REVKEYSIG", "KEYEXPIRED", "SIGEXPIRED"}
    if any(fields and fields[0] in rejected for fields in status):
        return False
    valid = [fields for fields in status if fields and fields[0] == "VALIDSIG"]
    if len(valid) != 1 or len(valid[0]) < 11:
        return False
    # VALIDSIG includes the signing fingerprint and, if a subkey signed,
    # the primary fingerprint as its last field.
    return valid[0][1] == approved or valid[0][-1] == approved


def verify_source(source, runner: Callable, *, host_confirmed: bool) -> SourceVerification:
    """Fetch and verify one source without importing keys into the user keyring."""
    try:
        return _verify_source(source, runner, host_confirmed=host_confirmed)
    except OSError:
        return SourceVerification(None, None, "Could not use a temporary verification directory.")


def _verify_source(source, runner: Callable, *, host_confirmed: bool) -> SourceVerification:
    if not host_confirmed:
        return SourceVerification(None, None, "Host network is not available in this environment.")
    if source.name == "brave-origin":
        return _verify_brave(source, runner)
    with tempfile.TemporaryDirectory(prefix="nlzos-source-") as directory:
        root = Path(directory)
        home = root / "gnupg"
        home.mkdir(mode=0o700)
        files = {
            "key": (source.base_url + "/repodata/repomd.xml.key", root / "repo.key"),
            "reference": (source.reference_url, root / "reference.key"),
            "metadata": (source.base_url + "/repodata/repomd.xml", root / "repomd.xml"),
            "signature": (source.base_url + "/repodata/repomd.xml.asc", root / "repomd.xml.asc"),
        }
        for label, (url, path) in files.items():
            result = runner(("curl", "--fail", "--silent", "--show-error", "--location",
                             "--proto", "=https", "--proto-redir", "=https", "--connect-timeout", "3",
                             "--max-time", "5", "--output", str(path), "--", url))
            if result is None or result.returncode != 0:
                return SourceVerification(None, None, f"Could not retrieve {label}.")
        gpg = ("gpg", "--batch", "--no-options", "--homedir", str(home))
        fingerprints = []
        for label in ("key", "reference"):
            result = runner((*gpg, "--with-colons", "--show-keys", str(files[label][1])))
            if result is None or result.returncode != 0:
                return SourceVerification(None, None, f"Could not inspect {label}.")
            fingerprint = primary_fingerprint(result.stdout)
            if fingerprint is None:
                return SourceVerification(False, None, f"Invalid, expired or ambiguous {label}; expected {source.fingerprint}.")
            fingerprints.append(fingerprint)
        if any(fingerprint != source.fingerprint for fingerprint in fingerprints):
            return SourceVerification(False, None, f"Observed repository key {fingerprints[0]} and reference key {fingerprints[1]}; expected {source.fingerprint}.")
        imported = runner((*gpg, "--import", str(files["key"][1])))
        if imported is None or imported.returncode != 0:
            return SourceVerification(True, None, "Could not import the key into the temporary keyring.")
        signature = runner((*gpg, "--status-fd=1", "--verify", str(files["signature"][1]), str(files["metadata"][1])))
        if signature is None:
            return SourceVerification(True, None, "Could not run metadata signature verification.")
        valid = signature.returncode == 0 and valid_signature_status(signature.stdout, source.fingerprint)
        return SourceVerification(True, valid, "Metadata signature verified." if valid else "Metadata signature verification failed.")


def _verify_brave(source, runner: Callable) -> SourceVerification:
    """Check the confirmed Brave release key and metadata without trusting other keys."""
    if (source.base_url != "https://brave-browser-rpm-release.s3.brave.com/$basearch" or
            source.reference_url != "https://brave.com/signing-keys/"):
        return SourceVerification(False, None, "Brave repository identity does not match the confirmed release channel.")
    base = source.base_url.replace("$basearch", "x86_64")
    with tempfile.TemporaryDirectory(prefix="nlzos-brave-") as directory:
        root = Path(directory)
        home = root / "gnupg"
        home.mkdir(mode=0o700)
        files = {
            "key": ("https://brave-browser-rpm-release.s3.brave.com/brave-core.asc", root / "repo.key"),
            "metadata": (base + "/repodata/repomd.xml", root / "repomd.xml"),
            "signature": (base + "/repodata/repomd.xml.asc", root / "repomd.xml.asc"),
        }
        for label, (url, path) in files.items():
            result = runner(("curl", "--fail", "--silent", "--show-error", "--location",
                             "--proto", "=https", "--proto-redir", "=https", "--connect-timeout", "3",
                             "--max-time", "5", "--output", str(path), "--", url))
            if result is None or result.returncode != 0:
                return SourceVerification(None, None, f"Could not retrieve Brave {label}.")
        gpg = ("gpg", "--batch", "--no-options", "--homedir", str(home))
        inspected = runner((*gpg, "--with-colons", "--show-keys", str(files["key"][1])))
        if inspected is None or inspected.returncode != 0:
            return SourceVerification(None, None, "Could not inspect Brave key material.")
        if not contains_valid_primary_key(inspected.stdout, source.fingerprint):
            return SourceVerification(False, None, f"The confirmed Brave primary key is missing, invalid or ambiguous; expected {source.fingerprint}.")
        imported = runner((*gpg, "--import", str(files["key"][1])))
        if imported is None or imported.returncode != 0:
            return SourceVerification(True, None, "Could not import Brave keys into the temporary keyring.")
        signature = runner((*gpg, "--status-fd=1", "--verify", str(files["signature"][1]), str(files["metadata"][1])))
        if signature is None:
            return SourceVerification(True, None, "Could not run Brave metadata signature verification.")
        valid = signature.returncode == 0 and valid_signature_status(signature.stdout, source.fingerprint)
        return SourceVerification(True, valid, "Brave metadata signature verified with the confirmed key." if valid else "Brave metadata signature verification failed or used an unapproved key.")
