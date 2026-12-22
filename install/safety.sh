#!/bin/bash
# Shared by the bootstrap guard and direct main.py installs. Print only the
# validated openSUSE variant on success; never probe hardware or change state.
check_environment_safety() (
    export LC_ALL=C PATH=/usr/sbin:/usr/bin
    refuse() { printf '%s\n' "$1" >&2; exit 1; }

    [[ $EUID -eq 0 ]] || refuse 'Root privileges are required. Run the installer with sudo.'
    arch=$(uname -m) && [[ $arch == x86_64 ]] || refuse 'This installer requires x86_64.'
    kernel=$(uname -r) && [[ -n $kernel ]] || refuse 'Could not identify the running kernel.'
    case ${kernel,,} in
        *microsoft*|*wsl*) refuse 'Refusing to install inside WSL.' ;;
    esac

    os_release=/etc/os-release
    [[ -e $os_release ]] || os_release=/usr/lib/os-release
    id=$(grep '^ID=' "$os_release") || refuse 'Could not identify the distribution.'
    release_pattern="^ID=([\"']?)opensuse-(tumbleweed|slowroll)\\1$"
    [[ $id =~ $release_pattern ]] || refuse 'This installer requires openSUSE Tumbleweed or Slowroll.'
    variant=${BASH_REMATCH[2]}
    grep -Eiq '^(VARIANT_ID|IMAGE_ID)=.*(transactional|live)' "$os_release"
    [[ $? == 1 ]] || refuse 'Transactional or live image detected, or release information unavailable.'

    # Both a negative answer and a probe error can exit 1. Only a clean
    # "none" for containers and silent negative for chroots establish safety.
    container=$(systemd-detect-virt --container 2>&1)
    [[ $? == 1 && $container == none ]] || refuse 'Container or WSL detected, or container check failed.'
    chroot=$(systemd-detect-virt --chroot 2>&1)
    [[ $? == 1 && -z $chroot && / -ef /proc/1/root ]] || refuse 'Chroot detected or chroot check failed.'

    if [[ -e /usr/sbin/transactional-update || -e /usr/bin/transactional-update ||
          -e /etc/transactional-update.conf || -e /usr/etc/transactional-update.conf ||
          -e /run/transactional-update || -e /var/lib/transactional-update ]]; then
        refuse 'Refusing to install on a transactional system.'
    fi
    if [[ -e /run/live || -e /run/initramfs/live || -e /run/initramfs/livedev ]]; then
        refuse 'Refusing to install on a live system.'
    fi
    grep -Eq '(^|[[:space:]])(rd\.live\.|root=live(:|[[:space:]]|$)|boot=live|kiwi_live=)' /proc/cmdline
    [[ $? == 1 ]] || refuse 'Live boot detected or kernel command line unavailable.'

    mount=$(findmnt -rn -o FSTYPE,OPTIONS --mountpoint / 2>&1) || refuse 'Could not inspect the root mount.'
    [[ $mount =~ ^([[:alpha:]][[:alnum:]_.-]*)[[:blank:]]([^[:space:]]+)$ ]] || refuse 'Ambiguous or missing root mount.'
    case ${BASH_REMATCH[1]} in
        overlay|overlayfs|aufs|squashfs|iso9660|erofs|tmpfs|ramfs|rootfs) refuse 'Refusing to install on a live system.' ;;
        none|unknown|auto) refuse 'Could not identify the root filesystem.' ;;
    esac
    options=,${BASH_REMATCH[2]},
    [[ $options == *,rw,* && $options != *,ro,* ]] || refuse 'Could not confirm a read-write root filesystem.'
    printf '%s\n' "$variant"
)

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
    check_environment_safety
fi
