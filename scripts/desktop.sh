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

check_config "$source_dir/greetd.toml" "$greetd_config"
check_config "$source_dir/greeter-niri.kdl" "$greeter_niri"
if [[ -e $dms_link || -L $dms_link ]]; then
    [[ -L $dms_link && $(readlink -f -- "$dms_link") == "$dms_unit" ]] ||
        fail "Existing DMS dependency differs at $dms_link. Review it before rerunning."
fi

[[ -f $greetd_config ]] || install -D -m 0644 -- "$source_dir/greetd.toml" "$greetd_config"
[[ -f $greeter_niri ]] || install -D -m 0644 -- "$source_dir/greeter-niri.kdl" "$greeter_niri"
if [[ ! -L $dms_link ]]; then
    mkdir -p -- "$(dirname -- "$dms_link")"
    ln -s -- "$dms_unit" "$dms_link"
fi
[[ $(systemctl is-enabled greetd.service || true) == enabled ]] || systemctl enable greetd.service
[[ $boot_target == graphical.target ]] || systemctl set-default graphical.target
printf 'Desktop configured. Select Niri in Dux Greeter after a manual reboot.\n'