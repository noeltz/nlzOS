#!/usr/bin/env bash
# Render the Pages entry point to stdout for a published nlzOS commit.
set -euo pipefail

commit=${1:-}
[[ $commit =~ ^[0-9a-f]{40}$ ]] || { echo 'Usage: render-install-launcher.sh FULL_COMMIT' >&2; exit 2; }
url="https://codeload.github.com/noeltz/nlzOS/tar.gz/$commit"
archive=$(mktemp)
trap 'rm -f -- "$archive"' EXIT
curl -fsSL --proto '=https' --proto-redir '=https' -o "$archive" "$url"
checksum=$(sha256sum "$archive")
checksum=${checksum%% *}

printf '#!/usr/bin/env bash\nset -euo pipefail\ncommit=%s\nchecksum=%s\n' "$commit" "$checksum"
cat <<'LAUNCHER'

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
LAUNCHER