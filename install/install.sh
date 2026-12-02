#!/bin/bash
set -u
export LC_ALL=C

fail() {
    printf 'nlzOS: Error: %s\n' "$2" >&2
    exit "$1"
}

[[ $# -eq 0 ]] || fail 2 "Usage: sudo $0"
[[ $EUID -eq 0 ]] || fail 1 "Root privileges are required. Run: sudo $0"

os_release=/etc/os-release
[[ -e $os_release ]] || os_release=/usr/lib/os-release
# shellcheck source=/dev/null
if ! (unset ID; source "$os_release" && [[ ${ID:-} == opensuse-tumbleweed ]]); then
    fail 1 'This installer requires openSUSE Tumbleweed.'
fi

[[ -t 0 && -t 1 ]] || fail 1 'Run from an interactive terminal to review Zypper prompts.'

zypper=/usr/bin/zypper
[[ -x $zypper ]] || fail 1 'Zypper is missing or not executable at /usr/bin/zypper.'

printf 'nlzOS: Refreshing enabled repositories.\n'
"$zypper" refresh ||
    fail "$?" 'Repository refresh failed. Review the Zypper output above; the upgrade was not started.'

printf '\nnlzOS: Starting the distribution upgrade. Review the proposed changes before confirming.\n'
reboot_status=0
"$zypper" --no-refresh dup --no-force-resolution || reboot_status=$?
case $reboot_status in
    0)
        printf '\nnlzOS: Checking whether a reboot is needed.\n'
        "$zypper" --quiet needs-rebooting || reboot_status=$?
        ;;
    102) ;; # Zypper already reported a reboot recommendation.
    *) fail "$reboot_status" 'Distribution upgrade did not complete successfully. Review the Zypper output above.' ;;
esac

case $reboot_status in
    0) printf 'nlzOS: Zypper did not flag a reboot.\n' ;;
    102) printf 'nlzOS: Zypper recommends a reboot. Reboot manually when ready.\n' ;;
    *) fail "$reboot_status" 'The upgrade succeeded, but Zypper could not check reboot status.' ;;
esac

printf 'nlzOS: System preparation complete.\n'
