#!/bin/bash
# nlzOS hardware: memory / ZRAM.
# Half-RAM ZRAM capped at 8 GiB (zstd, priority 100), applied on next boot.
# Preserves zswap, unmanaged zram configuration and disk swap; never recreates
# active swap devices during installation.
set -euo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
# shellcheck source=common.sh
source "$here/common.sh"

own=/etc/systemd/zram-generator.conf.d/90-nlzos.conf

if [[ -r /sys/module/zswap/parameters/enabled && $(</sys/module/zswap/parameters/enabled) == Y ]]; then
    hardware_result memory skipped "zswap already enabled; zram left alone"
    exit 0
fi
for path in /{etc,run,usr/local/lib,usr/lib}/systemd/zram-generator.conf{,.d/*.conf}; do
    if [[ $path != "$own" && -s $path ]]; then
        hardware_result memory skipped "existing zram configuration at $path"
        exit 0
    fi
done
if [[ ! -e $own ]] && grep -q '^/dev/zram' /proc/swaps; then
    hardware_result memory skipped "an unmanaged zram swap device is active"
    exit 0
fi

status=0
write_config_file "$own" <<'EOF' || status=$?
[zram0]
zram-size = min(ram / 2, 8192)
compression-algorithm = zstd
swap-priority = 100
EOF
case $status in
    0) hardware_result memory reboot "zram configured (half RAM, max 8 GiB); effective next boot" ;;
    1) hardware_result memory unchanged "zram already configured" ;;
    *) hardware_result memory warning "could not write $own" ;;
esac
