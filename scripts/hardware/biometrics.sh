#!/bin/bash
# nlzOS hardware: biometrics (fingerprint).
#
# Installs are handled by the fingerprint profile (fprintd, fprintd-pam). This
# module wires pam_fprintd.so as `sufficient` (password always falls back) into
# per-service PAM overrides for sudo, sudo-i and polkit-1. It NEVER edits
# common-auth (pam-config managed) and NEVER touches the greetd stack: Noctalia
# drives unlock natively over fprintd D-Bus, and the greeter stays password-only
# so the login keyring auto-unlocks. Enrollment (fprintd-enroll) is a manual
# per-user step. Overrides are derived from the pristine vendor stack and only
# applied when the current state is exactly the vendor stock or our own result;
# any other local state is refused, never overwritten.
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
# shellcheck source=common.sh
source "$here/common.sh"

profile_active fingerprint || exit 0
require_packages fingerprint fprintd fprintd-pam || exit 0

if [[ ! -e /usr/lib64/security/pam_fprintd.so ]]; then
    hardware_result fingerprint warning "pam_fprintd.so missing; PAM left unchanged"
    exit 0
fi

results=$(/usr/bin/python3 -IB - <<'PY'
import os, stat, sys, tempfile
from pathlib import Path

services = ("sudo", "sudo-i", "polkit-1")
fprintd = b"auth       sufficient     pam_fprintd.so\n"
vendor_dir = Path("/usr/lib/pam.d")
local_dir = Path("/etc/pam.d")

def regular(path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"{path} is not a regular file")
    return info

def desired_for(stock):
    # Insert the fingerprint rule before the first auth rule so a successful
    # scan short-circuits to success and a failed/absent scan falls to password.
    lines = stock.splitlines(keepends=True)
    for i, line in enumerate(lines):
        if line.split() and line.split()[0] == b"auth":
            return b"".join(lines[:i]) + fprintd + b"".join(lines[i:])
    return stock + fprintd

def atomic_write(path, data):
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".nlzos-pam-")
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(data)
            os.fchmod(out.fileno(), 0o644)
            os.fchown(out.fileno(), 0, 0)
        os.replace(tmp, path)
    except BaseException:
        os.unlink(tmp)
        raise

for svc in services:
    vendor = vendor_dir / svc
    local = local_dir / svc
    try:
        regular(vendor)
        stock = vendor.read_bytes()
        desired = desired_for(stock)
        if local.exists() or local.is_symlink():
            regular(local)
            current = local.read_bytes()
            if current == desired:
                print(f"{svc}\tunchanged\tfingerprint already configured")
                continue
            if current != stock:
                print(f"{svc}\twarning\tunexpected local PAM state; left unchanged")
                continue
            backup = local.with_suffix(".before-nlzos")
            if not backup.exists():
                atomic_write(backup, stock)
            atomic_write(local, desired)
            print(f"{svc}\tconfigured\tfingerprint added (password fallback); revert: remove {local}")
        else:
            atomic_write(local, desired)
            print(f"{svc}\tconfigured\tfingerprint added (password fallback); revert: remove {local}")
    except (OSError, ValueError) as error:
        print(f"{svc}\twarning\t{error}")
PY
) || { hardware_result fingerprint warning "PAM configuration failed"; exit 0; }

while IFS=$'\t' read -r svc status detail; do
    [[ -n $svc ]] || continue
    hardware_result "fingerprint:$svc" "$status" "$detail"
done <<< "$results"

hardware_result fingerprint skipped "enrollment is manual: run fprintd-enroll as the user"
