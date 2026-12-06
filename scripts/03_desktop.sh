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

    /usr/bin/python3.13 -IB - /etc/greetd/config.toml "$1" <<'PY'
import os
import shutil
import stat
import sys
import tempfile
import tomllib
from pathlib import Path
target = Path(sys.argv[1])
check_only = sys.argv[2] == "--check"
expected = b'[terminal]\nvt = 1\n\n[default_session]\ncommand = "/usr/bin/noctalia-greeter-session"\nuser = "greeter"\n'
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

case $#:${1:-} in
    1:--check) check_greeter_config --check; exit 0 ;;
    0:) ;;
    *) fail 'Usage: 03_desktop.sh [--check]' ;;
esac

[[ -f /usr/bin/noctalia-greeter-session && -x /usr/bin/noctalia-greeter-session ]] ||
    fail 'The packaged Noctalia greeter session wrapper is missing or not executable.'
[[ -x /usr/bin/noctalia ]] || fail 'The packaged Noctalia shell is missing.'
getent passwd greeter >/dev/null || fail 'The packaged greeter account is missing.'
getent group greeter >/dev/null || fail 'The packaged greeter group is missing.'
tmpfiles_rule=/usr/lib/tmpfiles.d/noctalia-greeter.conf
state_rule='^[[:blank:]]*d[[:blank:]]+/var/lib/noctalia-greeter[[:blank:]]+0750[[:blank:]]+greeter[[:blank:]]+greeter[[:blank:]]+-[[:blank:]]*$'
if [[ ! -f $tmpfiles_rule ]] || ! grep -Eq "$state_rule" "$tmpfiles_rule"; then
    fail "The packaged Noctalia greeter state rule is missing or unexpected: $tmpfiles_rule."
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

check_greeter_config --configure
[[ $(systemctl is-enabled greetd.service || true) == enabled ]] || systemctl enable greetd.service
[[ $boot_target == graphical.target ]] || systemctl set-default graphical.target
printf 'Desktop configured. Select Niri in Noctalia Greeter after a manual reboot.\n'
