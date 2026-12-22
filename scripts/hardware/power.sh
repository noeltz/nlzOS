#!/bin/bash
# nlzOS hardware: power management and lid handling.
# - Lid: on hardware with a physical lid switch, lock-on-close without suspend
#   (Noctalia locks; logind ignores the lid for suspend, even docked).
# - Power: on battery-equipped systems, enable UPower and Power Profiles Daemon.
# No forced CPU governors, no competing TLP/tuned, no imposed power profile.
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
# shellcheck source=common.sh
source "$here/common.sh"

configure_lid() {
    if ! hardware_cap_true environment.bare-metal; then
        hardware_result lid skipped "not a confirmed physical host"
        return 0
    fi
    if ! hardware_cap_true input.lid-switch; then
        hardware_result lid skipped "no physical lid switch detected"
        return 0
    fi
    local path=/etc/systemd/logind.conf.d/90-nlzos.conf status=0
    write_config_file "$path" <<'EOF' || status=$?
[Login]
HandleLidSwitch=ignore
HandleLidSwitchExternalPower=ignore
HandleLidSwitchDocked=ignore
EOF
    case $status in
        0)
            systemctl restart systemd-logind.service
            hardware_result lid configured "lid locks without suspending (Noctalia); logind ignores lid"
            ;;
        1) hardware_result lid unchanged "lid policy already configured" ;;
        *) hardware_result lid warning "could not write $path" ;;
    esac
}

configure_power() {
    if ! profile_active power-management; then
        return 0
    fi
    require_packages power-management upower power-profiles-daemon || return 0
    if systemctl enable --now upower.service power-profiles-daemon.service; then
        hardware_result power-management configured "upower and power-profiles-daemon enabled"
    else
        hardware_result power-management warning "could not enable power services"
    fi
}

configure_lid
configure_power
