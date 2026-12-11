#!/usr/bin/env bash
set -euo pipefail

case " ${INSTALLER_ACTIVE_PROFILES:-} " in
    *' desktop '*) ;;
    *) exit 0 ;;
esac

fail() {
    printf 'Desktop setup: %s\n' "$*" >&2
    exit 1
}

check_greeter_config() {
    local dms_link=/etc/systemd/user/niri.service.wants/dms.service
    if [[ -e $dms_link || -L $dms_link ]]; then
        fail "Legacy DMS dependency at $dms_link. Review it before rerunning."
    fi

    /usr/bin/python3 -IB - /etc/greetd/config.toml "$1" <<'PY'
import os
import shutil
import stat
import sys
import tempfile
import tomllib
from pathlib import Path
target = Path(sys.argv[1])
check_only = sys.argv[2] == "--check"
expected = (
    b'[terminal]\nvt = 1\n\n[default_session]\n'
    b'command = "/usr/bin/tuigreet --time --remember --remember-session --cmd /usr/bin/niri-session '
    b'--env XDG_SESSION_TYPE=wayland --env XDG_CURRENT_DESKTOP=niri '
    b'--env XDG_SESSION_DESKTOP=niri"\nuser = "greeter"\n'
)
# greetd 0.10.3 uses literal /bin/sh; the Factory spec only substitutes $SHELL.
stock = {
    "terminal": {"vt": 1},
    "default_session": {"command": "agreety --cmd /bin/sh", "user": "greeter"},
}
try:
    try:
        metadata = target.lstat()
    except FileNotFoundError:
        metadata = None
    if metadata is not None:
        if not stat.S_ISREG(metadata.st_mode):
            raise ValueError(f"refusing to replace symlink or non-regular file {target}")
        original = target.read_bytes()
        if original == expected:
            sys.exit(0)
        data = tomllib.loads(original.decode("utf-8"))
        if data != stock or type(data["terminal"]["vt"]) is not int:
            raise ValueError(f"unexpected greetd configuration in {target}; review it before rerunning")

    if check_only:
        sys.exit(0)

    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as output:
        temporary = Path(output.name)
        try:
            output.write(expected)
            output.flush()
            if metadata is None:
                os.fchmod(output.fileno(), 0o644)
                os.link(temporary, target)
            else:
                os.fchown(output.fileno(), metadata.st_uid, metadata.st_gid)
                shutil.copystat(target, temporary)
                os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
    print(f"Updated the packaged greeter settings in {target}.")
except tomllib.TOMLDecodeError as error:
    sys.exit(f"Desktop setup: invalid greetd TOML in {target}: {error}")
except (OSError, ValueError) as error:
    sys.exit(f"Desktop setup: {error}")
PY
}

check_greetd_pam() {
    /usr/bin/python3 -IB - "$1" /etc/pam.d /usr/lib/pam.d /var/lib/nlzos <<'PY'
import os
import re
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

check_only = sys.argv[1] == "--check"
local, vendor, backup_dir = map(Path, sys.argv[2:])
target = local / "greetd"
stock = (b"#%PAM-1.0\n"
         b"auth     requisite      pam_nologin.so\n"
         b"auth     include        common-auth\n"
         b"account  include        common-account\n"
         b"password include        common-password\n"
         b"session  required       pam_loginuid.so\n"
         b"session  optional       pam_keyinit.so force revoke\n"
         b"session  include        common-session\n")
expected = stock.replace(b"auth     include        common-auth\n",
                         b"auth     include        common-auth\nauth     optional       pam_gnome_keyring.so use_authtok\n")
expected = expected.replace(b"session  include        common-session\n",
                            b"session  include        common-session\nsession  optional       pam_gnome_keyring.so auto_start\n")
backup = backup_dir / "pam-greetd.original"

def backup_origin():
    info = regular(backup, missing_ok=True)
    if info is None:
        return None
    trusted(info, backup, 0o600)
    data = backup.read_bytes()
    for origin in ("local", "vendor"):
        if data == origin.encode() + b"\n" + stock:
            return origin
    raise ValueError(f"unexpected or originless PAM backup {backup}; review it manually")

def regular(path, missing_ok=False, symlink_ok=False):
    try:
        info = path.stat() if symlink_ok else path.lstat()
    except FileNotFoundError:
        if missing_ok and not path.is_symlink():
            return None
        raise ValueError(f"missing or dangling PAM file {path}")
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"refusing symlink or non-regular PAM file {path}")
    return info

def trusted(info, path, mode=None):
    if info.st_uid != 0 or info.st_gid != 0 or info.st_mode & 0o022:
        raise ValueError(f"unsafe ownership or permissions on {path}")
    if mode is not None and stat.S_IMODE(info.st_mode) != mode:
        raise ValueError(f"unexpected permissions on {path}")

def effective(name):
    for directory in (local, vendor):
        path = directory / name
        if path.exists() or path.is_symlink():
            info = regular(path, symlink_ok=True)
            trusted(info, path)
            return path
    if not check_only:
        raise ValueError(f"missing PAM include {name}")
    return None

def inspect(name, active, stack):
    if name in stack:
        raise ValueError(f"recursive PAM include {name}")
    path = effective(name)
    if path is None:
        return
    for line in path.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        match = re.fullmatch(r"(-?\w+)\s+(\[[^]]+\]|\S+)\s+(\S+)(?:\s+(.*))?", line)
        if not match:
            raise ValueError(f"unrecognized PAM rule in {path}: {line}")
        kind, control, module, options = match.groups()
        if kind.lstrip("-") != active:
            continue
        if control in ("include", "substack"):
            if not re.fullmatch(r"[A-Za-z0-9_.-]+", module):
                raise ValueError(f"unsafe PAM include in {path}")
            inspect(module, active, (*stack, name))
        elif Path(module).name == "pam_gnome_keyring.so" and active in ("auth", "session"):
            args = (options or "").split()
            restrictions = [arg[8:] for arg in args if arg.startswith("only_if=")]
            if len(restrictions) != 1 or not restrictions[0] or "greetd" in restrictions[0].split(","):
                raise ValueError(f"common PAM keyring hook may run for greetd in {path}")

try:
    vendor_file = vendor / "greetd"
    vendor_info = regular(vendor_file, missing_ok=check_only)
    if vendor_info:
        trusted(vendor_info, vendor_file)
        if vendor_file.read_bytes() != stock:
            raise ValueError(f"unexpected packaged greetd PAM stack in {vendor_file}")
    info = regular(target, missing_ok=True)
    original = target.read_bytes() if info else stock
    if info:
        trusted(info, target)
        if original not in (stock, expected):
            raise ValueError(f"unexpected local greetd PAM stack in {target}")
        if original == expected:
            trusted(info, target, 0o644)
    for kind in ("auth", "account", "password", "session"):
        inspect("common-" + kind, kind, ())
    saved_origin = None
    if backup_dir.exists() or backup_dir.is_symlink():
        directory_info = backup_dir.lstat()
        if not stat.S_ISDIR(directory_info.st_mode):
            raise ValueError(f"unsafe backup directory {backup_dir}")
        trusted(directory_info, backup_dir)
        saved_origin = backup_origin()
    origin = "local" if info else "vendor"
    if original == expected:
        if saved_origin is None:
            raise ValueError(f"managed PAM override has no recovery backup at {backup}")
    elif saved_origin is not None and saved_origin != origin:
        raise ValueError(f"PAM backup origin conflicts with current stack: {backup}")
    if check_only:
        sys.exit(0)
    for package, version in (("greetd", "0.10.3"), ("gnome-keyring-pam", "51.1")):
        actual = subprocess.check_output(["rpm", "-q", "--qf", "%{VERSION}", package], text=True)
        if actual != version:
            raise ValueError(f"unverified {package} version {actual}; expected {version}")
        subprocess.run(["rpm", "-V", package], check=True)
    scripts = subprocess.check_output(["rpm", "-q", "--scripts", "gnome-keyring-pam"], text=True)
    if "--gnome_keyring-only_if=gdm,gdm-password,lxdm,lightdm,mdm,sddm" not in scripts:
        raise ValueError("unrecognized gnome-keyring-pam package scriptlet")
    if original == expected:
        sys.exit(0)
    backup_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    trusted(backup_dir.lstat(), backup_dir)
    parent_fd = os.open(backup_dir.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(parent_fd)
    finally:
        os.close(parent_fd)
    if saved_origin is None:
        with tempfile.NamedTemporaryFile(dir=backup_dir, delete=False) as output:
            temporary = Path(output.name)
            try:
                os.fchmod(output.fileno(), 0o600)
                os.fchown(output.fileno(), 0, 0)
                output.write(origin.encode() + b"\n" + stock)
                output.flush()
                os.fsync(output.fileno())
                try:
                    os.link(temporary, backup)
                except FileExistsError:
                    pass
            finally:
                temporary.unlink(missing_ok=True)
    if backup_origin() != origin:
        raise ValueError(f"PAM backup origin conflicts with current stack: {backup}")
    directory_fd = os.open(backup_dir, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)
    with tempfile.NamedTemporaryFile(dir=local, delete=False) as output:
        temporary = Path(output.name)
        try:
            os.fchown(output.fileno(), 0, 0)
            os.fchmod(output.fileno(), 0o644)
            output.write(expected)
            output.flush()
            os.fsync(output.fileno())
            if info is None:
                os.link(temporary, target)
            else:
                if target.lstat() != info or target.read_bytes() != original:
                    raise ValueError(f"PAM file changed during setup: {target}")
                os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
    trusted(regular(target), target, 0o644)
    if target.read_bytes() != expected:
        raise ValueError(f"PAM readback failed for {target}")
    print(f"Configured greetd keyring PAM; {origin} stock backed up at {backup}.")
except (OSError, UnicodeError, ValueError, subprocess.SubprocessError) as error:
    sys.exit(f"Desktop setup: PAM check failed: {error}")
PY
}

polkit_gnome_auto_installed() {
    [[ -r /var/lib/zypp/AutoInstalled ]] &&
        grep -Fxq polkit-gnome /var/lib/zypp/AutoInstalled
}

check_polkit_conflict() {
    local mode=${1:-configure} rpm_status
    if rpm -q polkit-gnome >/dev/null; then
        polkit_gnome_auto_installed ||
            fail 'The GNOME Polkit agent is installed explicitly and may conflict with KDE Polkit. Resolve it manually before rerunning.'
        if [[ $mode == --check ]]; then
            return 0
        fi
        printf 'Desktop setup: removing the automatically installed GNOME Polkit agent.\n'
        zypper --non-interactive remove polkit-gnome ||
            fail 'Could not remove the automatically installed GNOME Polkit agent.'
        if rpm -q polkit-gnome >/dev/null; then
            fail 'The GNOME Polkit agent is still installed after removal.'
        fi
    else
        rpm_status=$?
        [[ $rpm_status == 1 ]] || fail "Could not query the GNOME Polkit package (RPM exit $rpm_status)."
    fi
}

case $#:${1:-} in
    1:--check) check_greeter_config --check; check_greetd_pam --check; check_polkit_conflict --check; exit 0 ;;
    0:) ;;
    *) fail 'Usage: 03_desktop.sh [--check]' ;;
esac
check_polkit_conflict
check_greetd_pam --check

[[ -f /usr/bin/tuigreet && -x /usr/bin/tuigreet ]] ||
    fail 'The packaged tuigreet executable is missing or not executable.'
[[ -x /usr/bin/noctalia ]] || fail 'The packaged Noctalia shell is missing.'
getent passwd greeter >/dev/null || fail 'The packaged greeter account is missing.'
getent group greeter >/dev/null || fail 'The packaged greeter group is missing.'
cache=/var/cache/tuigreet
if [[ -e $cache || -L $cache ]]; then
    [[ -d $cache && ! -L $cache ]] || fail "Greeter cache $cache is not a directory or is a symlink."
    [[ $(stat -c %u -- "$cache") == "$(id -u greeter)" ]] ||
        fail "Greeter cache $cache is not owned by greeter; review it before rerunning."
    runuser -u greeter -- test -w "$cache" || fail "Greeter cache $cache is not writable by greeter."
else
    install -d -m 0755 -o greeter -g greeter -- "$cache" || fail "Could not create greeter cache $cache."
fi
[[ -f /usr/lib/systemd/user/niri.service ]] || fail 'The packaged Niri user service is missing.'
[[ -x /usr/bin/niri-session && -f /usr/share/wayland-sessions/niri.desktop ]] ||
    fail 'The packaged Niri login session is missing.'

manager=$(systemctl show --property=Id --value display-manager.service) ||
    fail 'Could not identify the display-manager service.'
for unit in display-manager.service gdm.service lightdm.service sddm.service; do
    [[ $unit != display-manager.service || $manager != greetd.service ]] || continue
    if systemctl is-active --quiet "$unit" || systemctl is-enabled --quiet "$unit"; then
        fail "$unit is active or enabled. Resolve the display manager conflict before rerunning."
    fi
done

boot_target=$(systemctl get-default)
case "$boot_target" in
    graphical.target|multi-user.target) ;;
    *) fail "Unexpected default boot target: $boot_target. Review it before rerunning." ;;
esac

agent_link=/etc/systemd/user/niri.service.wants/plasma-polkit-agent.service
agent=/usr/libexec/polkit-kde-authentication-agent-1
agent_unit=/usr/lib/systemd/user/plasma-polkit-agent.service
[[ -f $agent && -x $agent ]] || fail 'The packaged KDE Polkit agent executable is missing or not executable.'
[[ -f $agent_unit ]] || fail 'The packaged KDE Polkit agent user service is missing.'
[[ ! -e /etc/systemd/user/plasma-polkit-agent.service && ! -L /etc/systemd/user/plasma-polkit-agent.service ]] ||
    fail 'A local KDE Polkit service override or mask exists. Review it before rerunning.'
if [[ -e $agent_link || -L $agent_link ]]; then
    [[ -L $agent_link && $(readlink -f -- "$agent_link") == "$agent_unit" ]] ||
        fail "Conflicting KDE Polkit dependency at $agent_link. Review it before rerunning."
else
    systemctl --global add-wants niri.service plasma-polkit-agent.service ||
        fail 'Could not attach the KDE Polkit agent to Niri.'
    [[ -L $agent_link && $(readlink -f -- "$agent_link") == "$agent_unit" ]] ||
        fail "KDE Polkit dependency was not created as expected at $agent_link."
fi
printf 'Desktop setup: KDE Polkit agent configured for future Niri logins.\n'

check_greetd_pam --configure
check_greeter_config --configure
[[ $(systemctl is-enabled greetd.service || true) == enabled ]] || systemctl enable greetd.service
[[ $boot_target == graphical.target ]] || systemctl set-default graphical.target
printf 'Desktop configured. Log in to Niri from tuigreet after a manual reboot.\n'
