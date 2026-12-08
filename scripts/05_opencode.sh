#!/usr/bin/env bash
set -euo pipefail

# OpenCode is a per-user terminal tool; install it for the CLI profile.
case " ${INSTALLER_ACTIVE_PROFILES:-} " in
    *' cli '*) ;;
    *) exit 0 ;;
esac

fail() {
    printf 'OpenCode: %s\n' "$*" >&2
    exit 1
}

# The scripts stage runs as root; the official installer writes to $HOME.
if (( EUID == 0 )); then
    if [[ -z ${SUDO_USER:-} || ${SUDO_UID:-0} == 0 ]]; then
        printf 'OpenCode skipped: no non-root sudo caller.\n'
        exit 0
    fi
    user_shell=$(getent passwd "$SUDO_USER" | cut -d: -f7)
    exec /usr/bin/sudo -H -u "$SUDO_USER" -- /usr/bin/env "SHELL=$user_shell" /bin/bash -s < "$0"
fi

install_dir=$HOME/.opencode/bin
binary=$install_dir/opencode
link_dir=$HOME/.local/bin
link=$link_dir/opencode
version_url=https://opencode.ai/update/api/latest/cli/npm
installer_url=https://opencode.ai/v2/install

installed_version() {
    [[ -x $binary ]] || return 1
    local reported
    reported=$("$binary" --version 2>/dev/null) || return 1
    reported=${reported##* }
    printf '%s\n' "${reported#v}"
}

at_least() {
    [[ $1 == "$2" ]] && return 0
    [[ $(printf '%s\n%s\n' "$1" "$2" | sort -V | tail -n 1) == "$1" ]]
}

link_binary() {
    install -d -m 0755 -- "$link_dir"
    if [[ -L $link || -e $link ]]; then
        [[ $(readlink -f -- "$link") == "$(readlink -f -- "$binary")" ]] ||
            fail "refusing to replace existing $link; remove it and rerun."
    else
        ln -s -- "$binary" "$link"
    fi
}

command -v curl >/dev/null 2>&1 || fail 'curl is required.'
[[ -n ${HOME:-} && $HOME == /* ]] || fail 'HOME is not set.'

target=$(curl -fsSL --proto '=https' --tlsv1.2 "$version_url" |
    sed -n 's/.*"version":"\([^"]*\)".*/\1/p') || fail 'could not determine the latest version.'
[[ -n $target ]] || fail 'could not determine the latest version.'

if current=$(installed_version); then
    if at_least "$current" "$target"; then
        link_binary
        printf 'OpenCode %s already installed (latest %s).\n' "$current" "$target"
        exit 0
    fi
fi

printf 'OpenCode: installing %s for %s.\n' "$target" "$(id -un)"
tmp=$(mktemp "${TMPDIR:-/tmp}/opencode-installer.XXXXXX")
trap 'rm -f -- "$tmp"' EXIT
curl -fsSL --proto '=https' --tlsv1.2 "$installer_url" -o "$tmp" ||
    fail 'could not download the official installer.'
bash "$tmp" --no-modify-path --version "$target"

current=$(installed_version) || fail "installer finished but $binary is missing."
[[ $current == "$target" ]] || fail "expected $target, found $current."
link_binary
printf 'OpenCode %s installed at %s; linked from %s.\n' "$current" "$binary" "$link"
