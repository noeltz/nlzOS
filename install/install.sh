#!/bin/bash
set -u
export NLZOS_USER_LOCALE=${LC_ALL:-${LC_MESSAGES:-${LANG:-C}}}
export LC_ALL=C

status() {
    if [[ -t 1 && -z ${NO_COLOR:-} && ${TERM:-} != dumb ]]; then
        printf '\033[35mnlzOS\033[0m: %s\n' "$1"
    else
        printf 'nlzOS: %s\n' "$1"
    fi
}

fail() {
    if [[ -t 2 && -z ${NO_COLOR:-} && ${TERM:-} != dumb ]]; then
        printf '\033[31mnlzOS: FAILED\033[0m: %s\n' "$2" >&2
    else
        printf 'nlzOS: FAILED: %s\n' "$2" >&2
    fi
    exit "$1"
}

if [[ $# -ne 0 && ( $# -ne 2 || ${1:-} != --config || -z ${2:-} ) ]]; then
    fail 2 "Usage: sudo $0 [--config PATH]"
fi
[[ $EUID -eq 0 ]] || fail 1 "Root privileges are required. Run: sudo $0"

os_release=/etc/os-release
[[ -e $os_release ]] || os_release=/usr/lib/os-release
# shellcheck source=/dev/null
variant=$(unset ID; source "$os_release" && case ${ID:-} in
    opensuse-tumbleweed) echo tumbleweed ;;
    opensuse-slowroll) echo slowroll ;;
esac)
[[ -n $variant ]] || fail 1 'This installer requires openSUSE Tumbleweed or Slowroll.'

[[ -t 0 && -t 1 ]] || fail 1 'Run from an interactive terminal to review Zypper prompts.'

installer_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P) ||
    fail 1 'Could not locate the installer directory.'
[[ -r $installer_dir/main.py ]] ||
    fail 1 'The Python entry point is missing. Use the one-liner in the README or run from a checkout.'

# Refuse unsafe installation targets before any host change.
if command -v systemd-detect-virt >/dev/null 2>&1; then
    container=$(systemd-detect-virt --container 2>/dev/null || true)
    if [[ -n $container && $container != none ]]; then
        fail 1 "Refusing to install inside a container ($container)."
    fi
    if systemd-detect-virt --chroot >/dev/null 2>&1; then
        fail 1 'Refusing to install inside a chroot.'
    fi
fi
if [[ -e /run/live || -e /run/initramfs/live ]]; then
    fail 1 'Refusing to install on a live system.'
fi
if command -v findmnt >/dev/null 2>&1; then
    root_fstype=$(findmnt -n -o FSTYPE / 2>/dev/null)
    root_opts=$(findmnt -n -o OPTIONS / 2>/dev/null)
    case $root_fstype in
        overlay|squashfs|iso9660) fail 1 'Refusing to install on a live system.' ;;
    esac
    if [[ ,$root_opts, == *,ro,* ]]; then
        fail 1 'Refusing to install on a read-only root filesystem.'
    fi
fi

# Optional installer-wide recovery snapshot, opened before the first host change.
# main.py closes the pair (post snapshot) on completion or failure.
export NLZOS_SNAPPER_PRE=""
if command -v snapper >/dev/null 2>&1 && snapper -c root list >/dev/null 2>&1; then
    pre_number=$(snapper create --type pre --cleanup-algorithm number --print-number \
        --description "nlzOS: before installation" 2>/dev/null) || pre_number=""
    if [[ -n $pre_number ]]; then
        export NLZOS_SNAPPER_PRE=$pre_number
        status "Recovery snapshot: pre #$pre_number"
    else
        status 'WARNING: could not create a pre-installation snapshot; continuing without one.'
    fi
fi

zypper=/usr/bin/zypper
[[ -x $zypper ]] || fail 1 'Zypper is missing or not executable at /usr/bin/zypper.'

# Rich renders every installer stage; this guard only installs its runtime.
# python3-base and python3-rich are capabilities, so Zypper picks the
# distribution's default Python flavor instead of a pinned version.
python3=/usr/bin/python3
runtime=()
"$python3" -c 'import tomllib' 2>/dev/null || runtime+=(python3-base)
"$python3" -c 'import rich' 2>/dev/null || runtime+=(python3-rich)

if (( ${#runtime[@]} )); then
    status "Preparing the installer runtime: ${runtime[*]}"
    repository_table=$("$zypper" --terse --no-refresh repos --uri) ||
        fail "$?" 'Could not list repositories for runtime installation.'
    case $variant in
        tumbleweed) official_paths=(tumbleweed/repo/oss update/tumbleweed) ;;
        slowroll) official_paths=(slowroll/repo/oss update/slowroll/repo/oss) ;;
    esac
    # Use Zypper's repository numbers; aliases vary across installations.
    official_repos=$(awk -F ' *\\| *' -v oss="${official_paths[0]}" -v update="${official_paths[1]}" '
        NF == 7 && $1 ~ /^ *[0-9]+$/ && $4 == "Yes" && $5 ~ /Yes$/ {
            uri = $7
            sub(/\/+$/, "", uri)
            if (uri ~ "^https?://(download|cdn)\\.opensuse\\.org/(" oss "|" update ")$") print $1 + 0
        }
    ' <<< "$repository_table") || fail "$?" 'Could not identify official runtime repositories.'
    [[ -n $official_repos ]] ||
        fail 1 "Enable an official ${variant^} OSS or Update repository with GPG checking and rerun nlzOS."
    repo_args=()
    refresh_repos=()
    while IFS= read -r number; do
        refresh_repos+=("$number")
        repo_args+=(--repo "$number")
    done <<< "$official_repos"

    runtime_status=0
    "$zypper" --quiet --no-refresh install "${repo_args[@]}" \
        --no-force-resolution -- "${runtime[@]}" || runtime_status=$?
    if (( runtime_status != 0 )); then
        status 'Repository metadata is stale; refreshing before the runtime install.'
        "$zypper" refresh -- "${refresh_repos[@]}" ||
            fail "$?" 'Repository refresh failed while preparing the installer runtime.'
        runtime_status=0
        "$zypper" --quiet --no-refresh install "${repo_args[@]}" \
            --no-force-resolution -- "${runtime[@]}" || runtime_status=$?
    fi
    case $runtime_status in
        0|102) ;;
        *) fail "$runtime_status" 'Could not install the Python and Rich runtime. Review the Zypper output above.' ;;
    esac
fi

[[ -x $python3 ]] || fail 1 'The Python runtime is missing at /usr/bin/python3.'
"$python3" -c 'import tomllib' 2>/dev/null ||
    fail 1 'nlzOS requires Python 3.11 or newer at /usr/bin/python3.'
"$python3" -c 'import rich' 2>/dev/null ||
    fail 1 'The Rich runtime is not importable by /usr/bin/python3.'
exec "$python3" -IB "$installer_dir/main.py" "$@"
