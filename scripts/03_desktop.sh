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
previous = (
    b'[terminal]\nvt = 1\n\n[default_session]\n'
    b'command = "/usr/bin/tuigreet --time --cmd /usr/bin/niri-session '
    b'--env XDG_SESSION_TYPE=wayland --env XDG_CURRENT_DESKTOP=niri '
    b'--env XDG_SESSION_DESKTOP=niri"\nuser = "greeter"\n'
)
expected = previous.replace(b'tuigreet --time --cmd', b'tuigreet --time --remember --remember-session --cmd')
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
        if original != previous:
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
if rpm -q polkit-gnome >/dev/null; then
    printf 'Desktop setup: Existing GNOME Polkit agent retained; automatic migration to KDE is out of scope.\n'
    if [[ -e $agent_link || -L $agent_link ]]; then
        fail "Existing KDE Polkit dependency at $agent_link may conflict with GNOME. Review it before rerunning."
    fi
else
    rpm_status=$?
    [[ $rpm_status == 1 ]] || fail "Could not query the GNOME Polkit package (RPM exit $rpm_status)."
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
fi

check_greeter_config --configure
[[ $(systemctl is-enabled greetd.service || true) == enabled ]] || systemctl enable greetd.service
[[ $boot_target == graphical.target ]] || systemctl set-default graphical.target
printf 'Desktop configured. Log in to Niri from tuigreet after a manual reboot.\n'
