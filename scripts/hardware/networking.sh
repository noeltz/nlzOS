#!/bin/bash
# nlzOS hardware: networking (Bluetooth and WWAN).
# Enables the management infrastructure but preserves radio preferences:
# no forced rfkill unblock, no forced power-on, no cellular connection setup.
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
# shellcheck source=common.sh
source "$here/common.sh"

configure_bluetooth() {
    profile_active bluetooth || return 0
    require_packages bluetooth bluez || return 0
    if ! systemctl enable --now bluetooth.service; then
        hardware_result bluetooth warning "could not enable bluetooth.service"
        return 0
    fi
    # Report radio state without overriding it (user preference / airplane mode).
    local state="unknown"
    if command -v rfkill >/dev/null 2>&1 && [[ $(rfkill list bluetooth 2>/dev/null || true) == *"blocked: yes"* ]]; then
        state="radio blocked (preserved)"
    elif [[ $(timeout 10 bluetoothctl show 2>/dev/null || true) == *"Powered: yes"* ]]; then
        state="adapter powered"
    else
        state="adapter off (preserved)"
    fi
    hardware_result bluetooth configured "bluetooth.service enabled; $state"
}

configure_wwan() {
    profile_active wwan || return 0
    require_packages wwan ModemManager || return 0
    if systemctl enable --now ModemManager.service; then
        hardware_result wwan configured "ModemManager enabled; no cellular connection configured"
    else
        hardware_result wwan warning "could not enable ModemManager.service"
    fi
}

configure_bluetooth
configure_wwan
if ! profile_active bluetooth && ! profile_active wwan; then
    hardware_result networking skipped "no networking hardware profile active"
fi
