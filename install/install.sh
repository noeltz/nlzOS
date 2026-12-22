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
[[ -t 0 && -t 1 ]] || fail 1 'Run from an interactive terminal to review Zypper prompts.'

installer_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P) ||
    fail 1 'Could not locate the installer directory.'
[[ -r $installer_dir/main.py ]] ||
    fail 1 'The Python entry point is missing. Use the one-liner in the README or run from a checkout.'

# shellcheck source=install/safety.sh
source "$installer_dir/safety.sh" || fail 1 'Could not load the installation safety checks.'
variant=$(check_environment_safety 2>&1) || fail 1 "$variant"
zypper=/usr/bin/zypper
[[ -x $zypper ]] || fail 1 'Zypper is missing or not executable at /usr/bin/zypper.'

# Optional installer-wide recovery snapshot, opened before the first host change.
# main.py closes the pair (post snapshot) on completion or failure. The marker
# covers failures before Python takes over and interruptions during it.
export NLZOS_SNAPPER_PRE=""
export NLZOS_SNAPPER_STATE=""
close_snapper() {
    local rc=$?
    if [[ -n ${NLZOS_SNAPPER_STATE:-} && -e ${NLZOS_SNAPPER_STATE:-} ]]; then
        rm -f -- "$NLZOS_SNAPPER_STATE"
        status 'Creating post-installation recovery snapshot...' >&2
        if ! snapper create --type post --pre-number "$NLZOS_SNAPPER_PRE" \
            --cleanup-algorithm number --description "nlzOS: interrupted" >/dev/null 2>&1; then
            status 'WARNING: could not create the post-installation snapshot.' >&2
        fi
    fi
    exit "$rc"
}
if command -v snapper >/dev/null 2>&1; then
    status 'Checking Snapper recovery and creating pre-installation snapshot (this may take a few seconds)...'
    if snapper -c root list >/dev/null 2>&1; then
        pre_number=$(snapper create --type pre --cleanup-algorithm number --print-number \
            --description "nlzOS: before installation" 2>/dev/null) || pre_number=""
        if [[ -n $pre_number ]]; then
            export NLZOS_SNAPPER_PRE=$pre_number
            export NLZOS_SNAPPER_STATE="/run/nlzos-snapper-$pre_number"
            : > "$NLZOS_SNAPPER_STATE"
            chmod 600 "$NLZOS_SNAPPER_STATE"
            trap close_snapper EXIT
            status "Recovery snapshot: pre #$pre_number"
        else
            status 'WARNING: could not create a pre-installation snapshot; continuing without one.'
        fi
    else
        status 'WARNING: Snapper root configuration unavailable; continuing without a snapshot.'
    fi
fi

# Rich renders every installer stage; this guard only installs its runtime.
# python3-base and python3-rich are capabilities, so Zypper picks the
# distribution's default Python flavor instead of a pinned version.
python3=/usr/bin/python3
runtime=()
"$python3" -IB -c 'import tomllib' 2>/dev/null || runtime+=(python3-base)
"$python3" -IB -c 'import rich' 2>/dev/null || runtime+=(python3-rich)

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
    "$python3" -IB -c 'import tomllib, rich' 2>/dev/null ||
        fail 1 'nlzOS requires Python 3.11 or newer with Rich at /usr/bin/python3.'
fi

"$python3" -IB "$installer_dir/main.py" "$@"
status=$?
exit "$status"
