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

command -v dms-greeter >/dev/null || fail 'The dms-greeter executable is missing.'
getent passwd greeter >/dev/null || fail 'The packaged greeter account is missing.'
[[ -d /var/cache/dms-greeter ]] || fail 'The packaged greeter cache directory is missing.'
[[ -f /usr/lib/systemd/user/dms.service && -f /usr/lib/systemd/user/niri.service ]] ||
    fail 'The packaged DMS or Niri user service is missing.'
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

greetd_config=/etc/greetd/config.toml
dms_link=/etc/systemd/user/niri.service.wants/dms.service
dms_unit=/usr/lib/systemd/user/dms.service

if [[ -e $dms_link || -L $dms_link ]]; then
    [[ -L $dms_link && $(readlink -f -- "$dms_link") == "$dms_unit" ]] ||
        fail "Existing DMS dependency differs at $dms_link. Review it before rerunning."
fi

# The Dux Greeter RPM may have written the default session before this script runs.
/usr/bin/python3.13 -IB - "$greetd_config" <<'PY'
import os
import re
import shutil
import sys
import tempfile
import tomllib
from pathlib import Path
target = Path(sys.argv[1])
command = "/usr/bin/dms-greeter --command niri"
legacy = "dms-greeter --command niri -C /etc/greetd/niri.kdl"
try:
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise ValueError(f"refusing to replace non-regular file {target}")
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as output:
            output.write(f'[terminal]\nvt = 1\n\n[default_session]\ncommand = "{command}"\nuser = "greeter"\n'.encode())
        target.chmod(0o644)
        sys.exit(0)

    original = target.read_bytes()
    updated = original
    try:
        data = tomllib.loads(original.decode("utf-8"))
    except tomllib.TOMLDecodeError:
        # Some greetd configs ship the string next without TOML quotes.
        terminal = re.search(rb'(?m)^\[terminal\][ \t]*(?:#[^\r\n]*)?\r?\n((?:(?![ \t]*\[)[^\n]*\n)*)', original)
        if terminal is None:
            raise
        body, count = re.subn(rb'(?m)^([ \t]*vt[ \t]*=[ \t]*)next(?=[ \t]*(?:#|\r?$))',
                              rb'\g<1>"next"', terminal[1])
        if count != 1:
            raise
        updated = original[:terminal.start(1)] + body + original[terminal.end(1):]
        data = tomllib.loads(updated.decode("utf-8"))
        if data.get("terminal", {}).get("vt") != "next":
            raise ValueError("could not safely repair the terminal setting")
    session = data.get("default_session")
    if not isinstance(session, dict) or session.get("user") != "greeter":
        raise ValueError(f"unexpected default session user in {target}; review it before rerunning")
    if session.get("command") != command:
        if session.get("command") != legacy:
            raise ValueError(f"unexpected default session command in {target}; review it before rerunning")
        pattern = rb'''(?m)^([ \t]*command[ \t]*=[ \t]*)(["'])''' + re.escape(legacy.encode()) + rb'\2(?=[ \t]*(?:#|\r?$))'
        updated, count = re.subn(pattern, rb'\g<1>"' + command.encode() + b'"', updated)
        session["command"] = command
        if count != 1 or tomllib.loads(updated.decode("utf-8")) != data:
            raise ValueError(f"could not safely update the default session command in {target}")

    if updated == original:
        sys.exit(0)

    metadata = target.stat()
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as output:
        temporary = Path(output.name)
        try:
            output.write(updated)
            output.flush()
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

if [[ ! -L $dms_link ]]; then
    mkdir -p -- "$(dirname -- "$dms_link")"
    ln -s -- "$dms_unit" "$dms_link"
fi
[[ $(systemctl is-enabled greetd.service || true) == enabled ]] || systemctl enable greetd.service
[[ $boot_target == graphical.target ]] || systemctl set-default graphical.target
printf 'Desktop configured. Select Niri in Dux Greeter after a manual reboot.\n'