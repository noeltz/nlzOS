#!/usr/bin/env bash
set -euo pipefail

if (( EUID == 0 )) || [[ ! -t 0 || ! -t 1 ]]; then
    echo 'Run this from an interactive terminal as your normal desktop user.' >&2
    exit 2
fi
base=${XDG_DATA_HOME:-$HOME/.local/share}/nlz/installer
mkdir -p -- "$base"
work=$(mktemp -d -- "$base/main.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
curl -fsSL --proto '=https' --proto-redir '=https' \
    -o "$work/archive.tar.gz" https://codeload.github.com/noeltz/nlzOS/tar.gz/refs/heads/main
mkdir -- "$work/source"
tar -xzf "$work/archive.tar.gz" -C "$work/source" --strip-components=1 --no-same-owner
rm -- "$work/archive.tar.gz"
# Keep the extracted snapshot for local retries.
trap - EXIT
printf 'Run again locally: sudo bash %q\n' "$work/source/install/install.sh"
sudo bash "$work/source/install/install.sh" "$@"
