#!/bin/bash
# Noctalia unlocks over fprintd D-Bus. Never change login, greetd or shared PAM.
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
# shellcheck source=common.sh
source "$here/common.sh"

if ! profile_active fingerprint; then
    hardware_result fingerprint skipped "fingerprint profile not active"
    exit 0
fi
require_packages fingerprint fprintd fprintd-pam || exit 0

if ! devices=$(busctl --system --timeout=10s --json=short call net.reactivated.Fprint \
        /net/reactivated/Fprint/Manager net.reactivated.Fprint.Manager GetDevices 2>/dev/null) ||
    ! jq -se 'length == 1 and (.[0] | .type == "ao" and (.data | type == "array" and length == 1)
        and (.data[0] | type == "array" and all(.[]; test("^/net/reactivated/Fprint/Device/[0-9]+$"))))' \
        >/dev/null 2>&1 <<< "$devices"; then
    hardware_result fingerprint warning "could not verify fprintd readers; PAM left unchanged"
    exit 0
fi
if jq -e '.data[0] == []' >/dev/null <<< "$devices"; then
    hardware_result fingerprint warning "fprintd found no supported reader; PAM left unchanged"
    exit 0
fi

if ! results=$(/usr/bin/python3 -IB - <<'PY'
import os
import stat
import sys
import tempfile
from pathlib import Path

vendor = Path("/usr/lib/pam.d")
local = Path("/etc/pam.d")
backups = Path("/var/lib/nlzos")
security = Path("/usr/lib64/security")
sudo = (b"#%PAM-1.0\n"
        b"auth     include        common-auth\n"
        b"account  include        common-account\n"
        b"password include        common-password\n"
        b"session  optional       pam_keyinit.so revoke\n"
        b"session  include        common-session-nonlogin\n"
        b"# session  optional       pam_xauth.so\n")
stock = {
    "sudo": sudo,
    "sudo-i": sudo.replace(b"so revoke", b"so force revoke").replace(b"-nonlogin", b""),
    "polkit-1": (b"#%PAM-1.0\n\n"
                 b"auth       include      common-auth\n"
                 b"account    include      common-account\n"
                 b"password   include      common-password\n"
                 b"session    include      common-session\n"
                 b"session    optional     pam_keyinit.so revoke [force]\n"),
}
# Only a pseudo-terminal or virtual console may reach pam_fprintd. On errors skip it.
tty_gate = (b"auth [success=1 default=ignore] pam_succeed_if.so quiet tty =~ /dev/pts/[0-9]*\n"
            b"auth [success=ignore default=1] pam_succeed_if.so quiet tty =~ /dev/tty[0-9]*\n")
fingerprint = b"auth sufficient pam_fprintd.so\n"


def trusted(path, *, directory=False, mode=None, optional=False):
    try:
        info = path.lstat()
    except FileNotFoundError:
        if optional:
            return None
        raise
    valid = stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode) and info.st_nlink == 1
    if (not valid or info.st_uid or info.st_gid or info.st_mode & 0o7022
            or (mode is not None and stat.S_IMODE(info.st_mode) != mode)):
        raise ValueError(f"unsafe ownership, type or permissions on {path}")
    return info


def check(service, original):
    packaged = vendor / service
    target = local / service
    backup = backups / f"pam-{service}.original"
    trusted(packaged, mode=0o644)
    if packaged.read_bytes() != original:
        raise ValueError(f"unexpected packaged PAM stack in {packaged}")
    rules = (b"" if service == "polkit-1" else tty_gate) + fingerprint
    desired = original.replace(b"\nauth ", b"\n" + rules + b"auth ", 1)
    info = trusted(target, mode=0o644, optional=True)
    current = target.read_bytes() if info else None
    if current not in (None, original, desired):
        raise ValueError(f"unexpected local PAM stack in {target}")
    saved = trusted(backup, mode=0o600, optional=True)
    data = backup.read_bytes() if saved else None
    if current == desired:
        if data not in (b"vendor\n" + original, b"local\n" + original):
            raise ValueError(f"missing or invalid recovery backup: {backup}")
        return None
    recovery = (b"local\n" if info else b"vendor\n") + original
    if saved and data != recovery:
        raise ValueError(f"conflicting recovery backup: {backup}")
    return target, info, desired, backup, None if saved else recovery


def sync_directory(directory):
    fd = os.open(directory, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def publish(path, data, mode, previous=None):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        tmp = Path(out.name)
        try:
            os.fchown(out.fileno(), 0, 0)
            os.fchmod(out.fileno(), mode)
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
            if previous is None:
                os.link(tmp, path)
            else:
                if path.lstat() != previous or path.read_bytes() != stock[path.name]:
                    raise ValueError(f"PAM file changed during setup: {path}")
                os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
    sync_directory(path.parent)
    trusted(path, mode=mode)
    if path.read_bytes() != data:
        raise ValueError(f"PAM readback failed for {path}")


try:
    for directory in (vendor, local, backups, security):
        for parent in reversed(directory.parents):
            trusted(parent, directory=True)
        trusted(directory, directory=True, optional=directory == backups)
    for module in ("pam_fprintd.so", "pam_succeed_if.so"):
        if not trusted(security / module, optional=True):
            print(f"fingerprint\twarning\t{module} missing; PAM left unchanged")
            sys.exit(0)
    # Refuse the whole set before writing even the first backup on a conflict.
    plans = {name: check(name, original) for name, original in stock.items()}
    if any(plans.values()):
        backups.mkdir(mode=0o700, exist_ok=True)
        trusted(backups, directory=True)
        sync_directory(backups.parent)
    for name, plan in plans.items():
        if not plan:
            print(f"fingerprint:{name}\tunchanged\tfingerprint already configured")
            continue
        target, info, desired, backup, recovery = plan
        if recovery:
            publish(backup, recovery, 0o600)
        publish(target, desired, 0o644, info)
        print(f"fingerprint:{name}\tconfigured\tfingerprint with password fallback; recovery: {backup}")
except (OSError, ValueError) as error:
    print(f"PAM setup refused: {error}")
    sys.exit(78)
PY
); then
    hardware_result fingerprint failed "${results:-PAM setup failed}" || exit 78
    exit 78
fi
while IFS=$'\t' read -r profile status detail; do
    hardware_result "$profile" "$status" "$detail"
done <<< "$results"

hardware_result fingerprint skipped "enrollment is manual: run fprintd-enroll as the user"
