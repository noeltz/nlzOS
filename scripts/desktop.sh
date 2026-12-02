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

source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../config/system" && pwd -P)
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
greeter_niri=/etc/greetd/niri.kdl
dms_link=/etc/systemd/user/niri.service.wants/dms.service
dms_unit=/usr/lib/systemd/user/dms.service

check_config() {
    local source=$1 target=$2
    [[ ! -L $target ]] || fail "Refusing to replace symbolic link $target."
    if [[ -e $target ]] && ! { [[ -f $target ]] && cmp -s -- "$source" "$target"; }; then
        fail "Existing configuration differs at $target. Preserve or move it manually before rerunning."
    fi
}

check_config "$source_dir/greeter-niri.kdl" "$greeter_niri"
if [[ -e $dms_link || -L $dms_link ]]; then
    [[ -L $dms_link && $(readlink -f -- "$dms_link") == "$dms_unit" ]] ||
        fail "Existing DMS dependency differs at $dms_link. Review it before rerunning."
fi

# The Dux Greeter RPM may have written the default session before this script runs.
/usr/bin/python3.13 -IB - "$source_dir/greetd.toml" "$greetd_config" <<'PY'
import os
import re
import shutil
import sys
import tempfile
import tomllib
from pathlib import Path
template, target = map(Path, sys.argv[1:])
try:
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise ValueError(f"refusing to replace non-regular file {target}")
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as output:
            output.write(template.read_bytes())
        target.chmod(0o644)
        sys.exit(0)

    original = target.read_bytes()
    desired = tomllib.loads(template.read_text())["default_session"]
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
    if not isinstance(session, dict) or session.get("user") != desired["user"]:
        raise ValueError(f"unexpected default session user in {target}; review it before rerunning")
    if session.get("command") != desired["command"]:
        if session.get("command") != "/usr/bin/dms-greeter --command niri":
            raise ValueError(f"unexpected default session command in {target}; review it before rerunning")
        old = b'"/usr/bin/dms-greeter --command niri"'
        pattern = rb'(?m)^([ \t]*command[ \t]*=[ \t]*)' + re.escape(old) + rb'(?=[ \t]*(?:#|\r?$))'
        updated, count = re.subn(pattern, rb'\g<1>"' + desired["command"].encode() + b'"', updated)
        session["command"] = desired["command"]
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

[[ -f $greeter_niri ]] || install -D -m 0644 -- "$source_dir/greeter-niri.kdl" "$greeter_niri"
session_config=/etc/niri/config.kdl
if [[ ! -e $session_config && ! -L $session_config ]]; then
    stock_config=/usr/share/doc/packages/niri/default-config.kdl
    [[ -r $stock_config ]] || fail "Packaged Niri configuration is missing: $stock_config."
    binding='Mod+T hotkey-overlay-title="Open a Terminal: alacritty" { spawn "alacritty"; }'
    grep -Fq -- "$binding" "$stock_config" || fail "Could not find the stock Niri terminal binding in $stock_config."
    temporary=$(mktemp)
    trap 'rm -f -- "$temporary"' EXIT
    sed '/^[[:blank:]]*Mod+T /s/alacritty/kitty/g' "$stock_config" > "$temporary"
    /usr/bin/niri validate --config "$temporary" || fail 'The Kitty fallback configuration failed Niri validation.'
    install -D -m 0644 -- "$temporary" "$session_config"
    printf 'Installed the Niri fallback with Super+T bound to Kitty.\n'
fi
if [[ ! -L $dms_link ]]; then
    mkdir -p -- "$(dirname -- "$dms_link")"
    ln -s -- "$dms_unit" "$dms_link"
fi
[[ $(systemctl is-enabled greetd.service || true) == enabled ]] || systemctl enable greetd.service
[[ $boot_target == graphical.target ]] || systemctl set-default graphical.target
printf 'Desktop configured. Select Niri in Dux Greeter after a manual reboot.\n'