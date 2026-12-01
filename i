#!/usr/bin/env bash
set -euo pipefail
commit=5cc6b8e44c99d1fe6d98369e45c94ce7cb5d58cd
checksum=c28bc65747942aa43ad7f9ba6b0d49539df2b8b3426db0d7cb7662ed06ddd859

if (( EUID == 0 )) || [[ ! -t 0 || ! -t 1 ]]; then
    echo 'Run this from an interactive terminal as your normal desktop user.' >&2
    exit 2
fi
base=${XDG_DATA_HOME:-$HOME/.local/share}/nlz/installer
mkdir -p -- "$base"
work=$(mktemp -d -- "$base/.download.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
curl -fsSL --proto '=https' --proto-redir '=https' \
    -o "$work/archive.tar.gz" "https://codeload.github.com/noeltz/nlzOS/tar.gz/$commit"
printf '%s  %s\n' "$checksum" "$work/archive.tar.gz" | sha256sum --check --status || {
    echo 'Installer archive checksum did not match; nothing was installed.' >&2
    exit 1
}
mkdir -- "$work/source"
tar -xzf "$work/archive.tar.gz" -C "$work/source" --strip-components=1 --no-same-owner
# Keep the verified checkout available as a local fallback. Each invocation
# gets its own directory, so an existing checkout is never trusted or replaced.
destination=$(mktemp -d -- "$base/$commit.XXXXXXXX")
mv -- "$work/source" "$destination/source"
printf 'Run again locally: bash %q\n' "$destination/source/install/install.sh"
bash "$destination/source/install/install.sh" "$@"
