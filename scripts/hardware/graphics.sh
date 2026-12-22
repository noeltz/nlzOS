#!/bin/bash
# nlzOS hardware: graphics verification.
# Driver selection and package transactions are handled by main.py using native
# openSUSE/NVIDIA hardware recommendations. This module verifies the resulting
# state and reports it; it never installs packages or overrides GPU selection.
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
# shellcheck source=common.sh
source "$here/common.sh"

reported() {
    [[ -n ${INSTALLER_HARDWARE_RESULTS:-} && -r ${INSTALLER_HARDWARE_RESULTS:-} ]] || return 1
    jq -e --arg p "$1" 'select(.profile == $p)' "$INSTALLER_HARDWARE_RESULTS" >/dev/null 2>&1
}

if hardware_cap_true gpu.nvidia && ! reported graphics; then
    meta=$(rpm -qa --qf '%{NAME}\n' 2>/dev/null \
        | grep -E '^nvidia-open-driver-G[0-9]+-signed-kmp-meta$' | sort -V | tail -n 1 || true)
    if [[ -n $meta ]]; then
        if jq -e '(.hardware.graphics // []) | any(.vendor == "nvidia" and .driver == "nvidia" and .driver_bound == true)' \
            "$INSTALLER_HARDWARE_JSON" >/dev/null 2>&1; then
            hardware_result graphics unchanged "$meta installed and bound"
        else
            hardware_result graphics reboot "$meta installed; effective after reboot"
        fi
    else
        hardware_result graphics warning "NVIDIA GPU present without native open driver package; native stack preserved"
    fi
fi

if profile_active hybrid-graphics; then
    if require_packages hybrid-graphics switcheroo-control; then
        hardware_result hybrid-graphics unchanged "switcheroo-control available; native render offload defaults preserved"
    fi
fi

reported graphics || reported hybrid-graphics || hardware_result graphics skipped "native graphics stack; no configuration required"
