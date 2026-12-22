#!/bin/bash
# nlzOS hardware: virtualization guest integration services.
# Packages come from the automatic guest profiles; enable the unit they ship
# when present, preserving the host hypervisor configuration and channels.
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
# shellcheck source=common.sh
source "$here/common.sh"

enable_units() {
    local profile=$1 package=$2
    shift 2
    profile_active "$profile" || return 0
    require_packages "$profile" "$package" || return 0
    local enabled=0 unit
    for unit in "$@"; do
        if [[ $(systemctl list-unit-files --no-legend "$unit" 2>/dev/null || true) != "$unit"* ]]; then
            continue
        fi
        if systemctl is-enabled --quiet "$unit" 2>/dev/null && systemctl is-active --quiet "$unit" 2>/dev/null; then
            enabled=1
            continue
        fi
        if systemctl enable --now "$unit"; then
            enabled=1
        else
            hardware_result "$profile" warning "could not enable $unit"
            return 0
        fi
    done
    if (( enabled )); then
        hardware_result "$profile" configured "guest integration service enabled"
    else
        hardware_result "$profile" unchanged "guest integration package installed; no service unit to enable"
    fi
}

enable_units kvm qemu-guest-agent qemu-guest-agent.service
enable_units vmware open-vm-tools vmtoolsd.service
enable_units virtualbox virtualbox-guest-tools vboxservice.service
enable_units hyperv hyper-v hv_kvp_daemon.service hv_vss_daemon.service hv_fcopy_daemon.service
enable_units spice spice-vdagent spice-vdagentd.socket
if profile_active xen; then
    if require_packages xen xen-tools-domU; then
        hardware_result xen unchanged "Xen guest tools installed; no host service forced"
    fi
fi

if ! profile_active kvm && ! profile_active vmware && ! profile_active virtualbox \
    && ! profile_active hyperv && ! profile_active spice && ! profile_active xen; then
    hardware_result virtualization skipped "no guest integration profile active"
fi
