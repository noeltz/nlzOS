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
if ! (unset ID; source "$os_release" && [[ ${ID:-} == opensuse-tumbleweed ]]); then
    fail 1 'This installer requires openSUSE Tumbleweed.'
fi

[[ -t 0 && -t 1 ]] || fail 1 'Run from an interactive terminal to review Zypper prompts.'

installer_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P) ||
    fail 1 'Could not locate the installer directory.'
[[ -r $installer_dir/main.py ]] ||
    fail 1 'The Python entry point is missing. Use the archive one-liner in the V2 README or run from a checkout.'

zypper=/usr/bin/zypper
[[ -x $zypper ]] || fail 1 'Zypper is missing or not executable at /usr/bin/zypper.'

status 'Bootstrap and Python setup use separate numbered sections.'
status 'BOOTSTRAP 01 | Repository refresh'
status 'Review Zypper output and any signing-key questions below.'
"$zypper" refresh ||
    fail "$?" 'Repository refresh failed. Review the Zypper output above; the upgrade was not started.'

status 'BOOTSTRAP 02 | Distribution upgrade'
status 'Review Zypper output, proposed changes, conflicts, and signing-key questions below.'
upgrade_status=0
"$zypper" --no-refresh dup --no-force-resolution || upgrade_status=$?
case $upgrade_status in
    0|102) ;;
    *) fail "$upgrade_status" 'Distribution upgrade did not complete successfully. Review the Zypper output above.' ;;
esac

status 'BOOTSTRAP 03 | Runtime dependencies'
runtime_status=0
missing=()
for package in python313-base python313-rich chezmoi git curl unzip fontconfig zram-generator xdg-user-dirs; do
    /usr/bin/rpm -q --quiet "$package" || missing+=("$package")
done

if (( ${#missing[@]} )); then
    repository_table=$("$zypper" --terse --no-refresh repos --uri) ||
        fail "$?" 'Could not list repositories for runtime installation.'
    # Use Zypper's repository numbers; aliases vary across installations.
    official_repos=$(awk -F ' *\\| *' '
        NF == 7 && $1 ~ /^ *[0-9]+$/ && $4 == "Yes" && $5 ~ /Yes$/ &&
        $7 ~ /^https?:\/\/download\.opensuse\.org\/(tumbleweed\/repo\/oss|update\/tumbleweed)\/?$/ {
            print $1 + 0
        }
    ' <<< "$repository_table") || fail "$?" 'Could not identify official runtime repositories.'
    [[ -n $official_repos ]] ||
        fail 1 'Enable an official Tumbleweed OSS or Update repository with GPG checking and rerun nlzOS.'
    repo_args=()
    while IFS= read -r number; do
        repo_args+=(--repo "$number")
    done <<< "$official_repos"

    status "Installing missing runtime packages: ${missing[*]}"
    status 'Review Zypper output, proposed changes, conflicts, and signing-key questions below.'
    "$zypper" --no-refresh install "${repo_args[@]}" --name --no-recommends \
        --no-force-resolution -- "${missing[@]}" || runtime_status=$?
    case $runtime_status in
        0|102) ;;
        *) fail "$runtime_status" 'Runtime installation failed. Check the official repositories and review the Zypper output above.' ;;
    esac
else
    status 'Runtime packages are already installed.'
fi

status 'BOOTSTRAP 04 | Reboot check'
status 'Checking whether a reboot is needed.'
reboot_status=0
"$zypper" --quiet needs-rebooting || reboot_status=$?
case $reboot_status in
    0|102) ;;
    *) fail "$reboot_status" 'Zypper could not check reboot status.' ;;
esac
NLZOS_BOOTSTRAP_REBOOT='Not flagged by Zypper'
if (( upgrade_status == 102 || runtime_status == 102 || reboot_status == 102 )); then
    NLZOS_BOOTSTRAP_REBOOT='Recommended; reboot manually when ready'
    status 'Zypper recommends a reboot. Reboot manually when ready.'
else
    status 'Zypper did not flag a reboot.'
fi

[[ -x /usr/bin/python3.13 ]] || fail 1 'The runtime interpreter is missing at /usr/bin/python3.13.'
export NLZOS_BOOTSTRAP_REBOOT
status 'Bootstrap complete. Handing off to the separately numbered Python setup.'
exec /usr/bin/python3.13 -IB "$installer_dir/main.py" "$@"
