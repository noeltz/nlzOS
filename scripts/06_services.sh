#!/usr/bin/env bash
set -euo pipefail

case " ${INSTALLER_ACTIVE_PROFILES:-} " in
    *' desktop '*) ;;
    *) exit 0 ;;
esac

message() {
    printf 'System services: %s\n' "$*"
}

warn() {
    printf 'System services: WARNING: %s\n' "$*" >&2
}

require_packages() {
    local package missing=()
    for package in "$@"; do
        rpm -q "$package" >/dev/null || missing+=("$package")
    done
    if (( ${#missing[@]} )); then
        printf 'System services: missing packages: %s\n' "${missing[*]}" >&2
        exit 1
    fi
}

setup_bluetooth() {
    local show
    if ! compgen -G '/sys/class/bluetooth/hci*' >/dev/null; then
        message 'No Bluetooth hardware found; skipped.'
        return
    fi
    require_packages bluez
    systemctl enable --now bluetooth.service
    show=$(timeout 10 bluetoothctl show 2>/dev/null || true)
    if grep -q 'Powered: yes' <<< "$show"; then
        message 'Bluetooth: enabled and powered on.'
        return
    fi
    rfkill unblock bluetooth || true
    timeout 10 bluetoothctl power on >/dev/null 2>&1 || true
    show=$(timeout 10 bluetoothctl show 2>/dev/null || true)
    if grep -q 'Powered: yes' <<< "$show"; then
        message 'Bluetooth: enabled and powered on after unblocking.'
    else
        warn 'bluetooth.service is enabled but the adapter is not powered on; check bluetoothctl and rfkill.'
    fi
}

setup_power() {
    local devices
    if ! compgen -G '/sys/class/power_supply/BAT*' >/dev/null; then
        message 'No battery found; skipped upower and power-profiles-daemon.'
        return
    fi
    require_packages upower power-profiles-daemon
    systemctl enable --now upower.service power-profiles-daemon.service
    devices=$(upower -e || true)
    if grep -q '/battery_' <<< "$devices"; then
        message 'Power: upower and power-profiles-daemon enabled; battery reported.'
    else
        warn 'upower is running but no battery device was reported; check upower -e.'
    fi
}

setup_pipewire() {
    require_packages pipewire pipewire-pulseaudio wireplumber
    systemctl --global enable pipewire.socket pipewire-pulse.socket wireplumber.service
    message 'PipeWire: pipewire sockets and WirePlumber enabled for future logins.'
}

setup_bluetooth
setup_power
setup_pipewire