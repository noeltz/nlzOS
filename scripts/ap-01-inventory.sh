#!/usr/bin/env bash
# Read-only AP-01 inventory. Run on the host, in the project owner's terminal.
set -u
export PATH="/usr/sbin:/usr/bin:/sbin:/bin:$PATH"

run() {
    printf '\n>>> '
    printf '%q ' "$@"
    printf '\n'
    "$@"
    result=$?
    printf '[exit %s]\n' "$result"
}

printf '%s\n' 'nlzOS AP-01: read-only inventory; review output before sharing.'
printf '%s\n' 'Some checks prompt for sudo in this terminal. No packages or configuration are changed.'
run date -Is
run uname -m
run cat /etc/os-release
run systemd-detect-virt
printf '\n>>> UEFI directory\n'
if [ -d /sys/firmware/efi ]; then printf 'present\n'; else printf 'absent\n'; fi
for file in sys_vendor product_name bios_version bios_date; do
    if [ -r "/sys/class/dmi/id/$file" ]; then
        printf '%s: ' "$file"
        cat "/sys/class/dmi/id/$file"
    fi
done
run sudo bootctl status
run findmnt -T / -o TARGET,SOURCE,FSTYPE,FSROOT,OPTIONS
run findmnt -T /home -o TARGET,SOURCE,FSTYPE,FSROOT,OPTIONS
run findmnt -T /.snapshots -o TARGET,SOURCE,FSTYPE,FSROOT,OPTIONS
run lsblk -o NAME,SIZE,FSTYPE,TYPE,MOUNTPOINTS
run swapon --show
run sudo btrfs subvolume get-default /
run sudo snapper list-configs
run sudo snapper -c root get-config
run sudo snapper -c root list
run sudo sdbootutil list-entries
run systemctl is-active NetworkManager
run python3 -c 'import sys, tomllib; print("Python", sys.version.split()[0], "tomllib available")'
for executable in bash curl python3 sudo zypper rpm systemctl btrfs snapper sdbootutil nmcli; do
    if command -v "$executable" >/dev/null 2>&1; then
        printf '%s: available\n' "$executable"
    else
        printf '%s: unavailable\n' "$executable"
    fi
done
run zypper repos -u
run curl -fsSIL --max-time 20 https://download.opensuse.org/repositories/home:/duxlabs-dev:/dms/openSUSE_Tumbleweed/repodata/repomd.xml
run curl -fsSIL --max-time 20 https://download.opensuse.org/repositories/home:/duxlabs-dev:/dux-repo/openSUSE_Tumbleweed/repodata/repomd.xml
printf '\n%s\n' 'Inventory finished. Individual command exits are shown above; this is not an automatic pass/fail decision.'
