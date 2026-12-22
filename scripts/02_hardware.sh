#!/bin/bash
# Dispatch nlzOS hardware configuration modules in a fixed order.
#
# Each module is hardware-profile driven (see config.toml detection rules) and
# best effort: an isolated module failure is recorded and does not stop the
# others or the installer. Modules source hardware/common.sh themselves.
set -euo pipefail

here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
# shellcheck source=hardware/common.sh
source "$here/hardware/common.sh"

[[ $EUID == 0 && -r ${INSTALLER_HARDWARE_JSON:-} && -f ${INSTALLER_HARDWARE_RESULTS:-} ]] || {
    echo 'Hardware configuration requires the installer inventory and result file.' >&2
    exit 78
}

for module in memory power networking audio storage graphics virtualization biometrics; do
    script="$here/hardware/$module.sh"
    [[ -f $script ]] || { echo "Missing hardware module: $module" >&2; exit 78; }
    before=$(wc -l < "$INSTALLER_HARDWARE_RESULTS")
    bash "$script" || {
        status=$?
        # Unsafe local state (EX_CONFIG) and interruptions are not optional failures.
        if (( status == 78 || status >= 128 )); then
            echo "Hardware configuration stopped in $module (exit $status)" >&2
            exit "$status"
        fi
        hardware_result "$module" failed "module exited $status"
        continue
    }
    after=$(wc -l < "$INSTALLER_HARDWARE_RESULTS")
    if (( after == before )); then
        hardware_result "$module" failed "module exited without reporting a result"
    fi
done
