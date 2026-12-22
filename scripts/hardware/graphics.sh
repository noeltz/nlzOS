#!/bin/bash
# nlzOS hardware: graphics.
#
# Intel and AMD use the native kernel driver + Mesa stack; package dependencies
# provide them and no configuration is required.
#
# NVIDIA (Turing and newer): provision the official NVIDIA repository through the
# distribution repository-definition package, then install the newest signed
# open kernel-module meta package, which pulls the matching userspace via native
# dependencies. The prebuilt open KMP is Secure-Boot-signed, so no MOK enrollment
# is needed. Pre-Turing GPUs need the legacy proprietary driver + MOK and are left
# as a manual step. This automation is UNVERIFIED on NVIDIA hardware (author has
# Intel); it is best effort and every failure is reported, never fatal.
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
# shellcheck source=common.sh
source "$here/common.sh"

nvidia_turing_plus() {
    # Safety gate: the open kernel module supports Turing (device >= 0x1e00) and
    # newer. Older GPUs must not be given the open driver.
    local pci dev modern=1
    [[ -n ${INSTALLER_HARDWARE_JSON:-} && -r ${INSTALLER_HARDWARE_JSON:-} ]] || return 1
    while IFS= read -r pci; do
        [[ -n $pci ]] || continue
        dev=${pci#*:}
        if (( 16#$dev >= 16#1e00 )); then modern=0; fi
    done < <(jq -r '.hardware.graphics[]? | select(.vendor=="nvidia") | .pci_id // empty' \
             "$INSTALLER_HARDWARE_JSON" 2>/dev/null)
    return $modern
}

configure_nvidia() {
    hardware_cap_true gpu.nvidia || return 0

    if ! nvidia_turing_plus; then
        hardware_result graphics warning "NVIDIA pre-Turing GPU: legacy proprietary driver + MOK enrollment is a manual step (SDB:NVIDIA drivers)"
        return 0
    fi

    local variant repo_pkg
    variant=$(. /etc/os-release 2>/dev/null; case ${ID:-} in
        opensuse-tumbleweed) echo Tumbleweed ;;
        opensuse-slowroll) echo Slowroll ;;
    esac)
    if [[ -z $variant ]]; then
        hardware_result graphics warning "NVIDIA: could not determine openSUSE variant for the repository package"
        return 0
    fi
    repo_pkg="openSUSE-repos-${variant}-NVIDIA"

    if ! rpm -q "$repo_pkg" >/dev/null 2>&1; then
        if ! zypper --no-refresh install --name --no-force-resolution -- "$repo_pkg"; then
            hardware_result graphics warning "NVIDIA: could not install $repo_pkg"
            return 0
        fi
    fi

    local nvidia_alias
    nvidia_alias=$(zypper --terse repos 2>/dev/null \
        | awk -F'|' 'tolower($0) ~ /nvidia/ {gsub(/^[ \t]+|[ \t]+$/, "", $2); print $2; exit}')
    if [[ -n $nvidia_alias ]]; then
        zypper refresh -- "$nvidia_alias" || true
    fi

    local meta
    meta=$(zypper --no-refresh --terse search -t package nvidia-open-driver 2>/dev/null \
        | grep -oE 'nvidia-open-driver-G[0-9]+-signed-kmp-meta' | sort -u | sort -V | tail -n 1)
    if [[ -z $meta ]]; then
        hardware_result graphics warning "NVIDIA: no signed open kernel-module meta package found in the repository"
        return 0
    fi

    if zypper install --name --no-force-resolution -- "$meta"; then
        hardware_result graphics reboot "NVIDIA driver installed via $meta (Secure-Boot-signed, no MOK); effective after reboot"
    else
        hardware_result graphics warning "NVIDIA: driver transaction for $meta failed; review Zypper output"
    fi
}

configure_nvidia
