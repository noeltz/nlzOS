#!/bin/bash
set -euo pipefail

[[ $EUID -eq 0 ]] || { echo 'Optimization requires root.' >&2; exit 1; }
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
plymouth_args='plymouth.enable=0 rd.plymouth=0'

write_config() {
    local path=$1
    cat > "$tmp/config"
    if ! cmp -s -- "$tmp/config" "$path"; then
        install -D -m 0644 -- "$tmp/config" "$path"
        printf 'Applied %s\n' "$path"
    fi
}

optimize_boot() {
    local loader reported path timeout
    loader=$(sed -nE 's/^LOADER_TYPE="?([[:alnum:]-]+)"?$/\1/p' /etc/sysconfig/bootloader 2>/dev/null || true)
    reported=$(LC_ALL=C bootctl status 2>/dev/null | sed -n 's/^[[:space:]]*Product: //p' | head -n 1 || true)
    if [[ ( $reported == systemd-boot* && $loader != systemd-boot ) ||
          ( $loader == systemd-boot && $reported != systemd-boot* ) ]]; then
        echo 'Boot tuning skipped: could not confirm the configured systemd-boot loader is active.'
        return
    fi

    case $loader in
        systemd-boot|grub2-bls)
            path=/etc/kernel/cmdline.d/90-nlzos-plymouth.conf
            if ! cmp -s "$path" <(printf '%s\n' "$plymouth_args"); then
                if [[ -e $path ]]; then cp -a -- "$path" "$tmp/previous"; fi
                write_config "$path" <<< "$plymouth_args"
                # Update the running installation's entries, not older snapshots.
                if ! sdbootutil update-all-entries; then
                    if [[ -e $tmp/previous ]]; then
                        cp -a -- "$tmp/previous" "$path"
                    else
                        rm -f -- "$path"
                    fi
                    echo 'Could not refresh BLS entries; check boot entries before rebooting.' >&2
                    return 1
                fi
            fi
            timeout=$(sdbootutil get-timeout)
            if [[ $timeout != 2 ]]; then sdbootutil set-timeout 2; fi
            ;;
        grub2|grub2-efi)
            path=/etc/default/grub
            [[ -f $path ]] || { echo 'Boot tuning skipped: GRUB defaults are missing.'; return; }
            if ! grep -Fxq '# BEGIN nlzOS boot defaults' "$path"; then
                cp -an -- "$path" "$path.before-nlzos"
                cp -a -- "$path" "$tmp/grub"
                cat >> "$path" <<'EOF'

# BEGIN nlzOS boot defaults
GRUB_TIMEOUT=2
GRUB_TIMEOUT_STYLE=menu
GRUB_HIDDEN_TIMEOUT=
GRUB_CMDLINE_LINUX_DEFAULT="${GRUB_CMDLINE_LINUX_DEFAULT:-} plymouth.enable=0 rd.plymouth=0"
# END nlzOS boot defaults
EOF
                if ! grub2-mkconfig -o /boot/grub2/grub.cfg; then
                    cp -a -- "$tmp/grub" "$path"
                    echo 'Could not regenerate GRUB configuration; check it before rebooting.' >&2
                    return 1
                fi
            fi
            ;;
        *) echo 'Boot tuning skipped: no supported openSUSE bootloader configured.'; return ;;
    esac
    echo "Boot: $loader, 2-second menu and Plymouth disabled on next boot."
}

optimize_swap() {
    local path own=/etc/systemd/zram-generator.conf.d/90-nlzos.conf
    if [[ -r /sys/module/zswap/parameters/enabled && $(</sys/module/zswap/parameters/enabled) == Y ]]; then
        echo 'Zram skipped: zswap is already enabled.'
        return
    fi
    for path in /{etc,run,usr/local/lib,usr/lib}/systemd/zram-generator.conf{,.d/*.conf}; do
        if [[ $path != "$own" && -s $path ]]; then
            echo "Zram skipped: existing configuration at $path."
            return
        fi
    done
    if [[ ! -e $own ]] && grep -q '^/dev/zram' /proc/swaps; then
        echo 'Zram skipped: an existing zram swap device is active.'
        return
    fi
    write_config "$own" <<'EOF'
[zram0]
zram-size = ram / 2
compression-algorithm = zstd
swap-priority = 100
EOF
    echo 'Swap: zram configured for next boot; disk swap unchanged.'
}

disable_packagekit() {
    local transactions
    [[ $(systemctl show -p LoadState --value packagekit.service) != not-found ]] || return 0
    if systemctl is-active --quiet packagekit.service; then
        transactions=$(busctl --system --auto-start=no call org.freedesktop.PackageKit \
            /org/freedesktop/PackageKit org.freedesktop.PackageKit GetTransactionList) || transactions=unknown
        if [[ $transactions != 'ao 0' ]]; then
            echo 'PackageKit skipped: active transactions or status unavailable; rerun when idle.'
            return
        fi
    fi
    systemctl mask --now packagekit.service
}

optimize_snapper() {
    [[ -f /etc/snapper/configs/root ]] || { echo 'Snapper skipped: no root config.'; return; }
    local config=/etc/snapper/configs/root
    if ! grep -Fxq 'NUMBER_LIMIT="10"' "$config" ||
       ! grep -Fxq 'NUMBER_LIMIT_IMPORTANT="4"' "$config" ||
       ! grep -Fxq 'NUMBER_MIN_AGE="1800"' "$config"; then
        cp -an -- "$config" "$config.before-nlzos"
        snapper -c root set-config NUMBER_LIMIT=10 NUMBER_LIMIT_IMPORTANT=4 NUMBER_MIN_AGE=1800
    fi
    echo 'Snapper: retention configured; no cleanup run.'
}

configure_lid() {
    local path=/etc/systemd/logind.conf.d/90-nlzos.conf
    if cmp -s -- "$path" <(printf '[Login]\nHandleLidSwitch=ignore\nHandleLidSwitchExternalPower=ignore\n'); then
        return
    fi
    write_config "$path" <<'EOF'
[Login]
HandleLidSwitch=ignore
HandleLidSwitchExternalPower=ignore
EOF
    systemctl restart systemd-logind.service
    echo 'Lid: suspend disabled; niri locks on lid close.'
}

optimize_boot
optimize_swap
disable_packagekit
write_config /etc/zypp/zypp.conf.d/90-nlzos.conf <<'EOF'
[main]
download.max_concurrent_connections = 10
EOF
optimize_snapper
configure_lid
