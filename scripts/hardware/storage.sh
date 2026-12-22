#!/bin/bash
# nlzOS hardware: storage maintenance (periodic TRIM).
# Enables fstrim.timer only when discard is supported end-to-end and it is not
# already managed. Never runs an immediate trim, never changes schedulers or
# mount options, never touches encryption/RAID/LVM configuration.
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
# shellcheck source=common.sh
source "$here/common.sh"

if ! hardware_cap_true storage.trim-eligible; then
    hardware_result storage skipped "no end-to-end trim-eligible mounted filesystem detected"
    exit 0
fi
if ! systemctl list-unit-files fstrim.timer >/dev/null 2>&1; then
    hardware_result storage skipped "fstrim.timer not available"
    exit 0
fi
if systemctl is-enabled --quiet fstrim.timer; then
    hardware_result storage unchanged "fstrim.timer already enabled"
    exit 0
fi
if systemctl enable --now fstrim.timer; then
    hardware_result storage configured "fstrim.timer enabled for periodic TRIM"
else
    hardware_result storage warning "could not enable fstrim.timer"
fi
