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

for module in memory power networking audio storage graphics biometrics; do
    script="$here/hardware/$module.sh"
    [[ -f $script ]] || continue
    if ! bash "$script"; then
        hardware_result "$module" failed "module exited nonzero"
    fi
done
