#!/bin/bash
set -euo pipefail

# nlzOS-cc is the administrative control centre for this system. Install it,
# with its bundled plugins, for the non-root sudo caller on every run, so one
# installer pass always leaves a usable `nlz`.
if (( EUID == 0 )); then
    if [[ -z ${SUDO_USER:-} || ${SUDO_UID:-0} == 0 ]]; then
        printf 'nlzOS-cc skipped: no non-root sudo caller.\n'
        exit 0
    fi
    user_shell=$(getent passwd "$SUDO_USER" | cut -d: -f7)
    exec /usr/bin/sudo -H -u "$SUDO_USER" -- /usr/bin/env "SHELL=$user_shell" /bin/bash -s < "$0"
fi

fail() {
    printf 'nlzOS-cc: %s\n' "$*" >&2
    exit 1
}

archive=https://codeload.github.com/noeltz/nlzOS-cc/tar.gz/refs/heads/main
go_versions=https://go.dev/dl/?mode=json

command -v curl >/dev/null 2>&1 || fail 'curl is required.'
command -v tar >/dev/null 2>&1 || fail 'tar is required.'
[[ $(uname -m) == x86_64 ]] || fail "the fallback Go toolchain has no $(uname -m) build."

# A root-run installer may carry root's XDG_CONFIG_HOME; the plugins belong to
# the caller, so pin the location the same way 04_xdg_user_dirs.sh does.
config_home=${NLZOS_XDG_CONFIG_HOME:-}
if [[ $config_home != /* ]]; then
    config_home=$HOME/.config
fi
export XDG_CONFIG_HOME=$config_home

tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT

curl -fsSL --proto '=https' --tlsv1.2 -o "$tmp/source.tar.gz" "$archive" ||
    fail 'could not download the nlzOS-cc source.'
mkdir "$tmp/source"
tar -xzf "$tmp/source.tar.gz" -C "$tmp/source" --strip-components=1 --no-same-owner ||
    fail 'could not unpack the nlzOS-cc source.'

# Build with the host toolchain when it exists; otherwise use a throwaway one,
# so the minimal system never gains Go as a package.
go=go
if command -v go >/dev/null 2>&1; then
    printf 'nlzOS-cc: building with %s\n' "$(go version)"
else
    go_version=$(curl -fsSL --proto '=https' --tlsv1.2 "$go_versions" |
        sed -n 's/.*"version": *"go\([0-9][0-9.]*\)".*/\1/p' | head -n 1) ||
        fail 'could not determine the current Go version.'
    [[ -n $go_version ]] || fail 'could not determine the current Go version.'
    printf 'nlzOS-cc: no Go toolchain found; downloading go%s\n' "$go_version"
    curl -fsSL --proto '=https' --tlsv1.2 -o "$tmp/go.tar.gz" \
        "https://go.dev/dl/go$go_version.linux-amd64.tar.gz" ||
        fail 'could not download the Go toolchain.'
    mkdir "$tmp/go"
    tar -xzf "$tmp/go.tar.gz" -C "$tmp/go" --strip-components=1 --no-same-owner ||
        fail 'could not unpack the Go toolchain.'
    go=$tmp/go/bin/go
fi

PATH="$(dirname "$(command -v "$go")"):$PATH" bash "$tmp/source/scripts/install-dev.sh" ||
    fail 'the nlzOS-cc installer failed.'
