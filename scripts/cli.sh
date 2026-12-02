#!/usr/bin/env bash
set -euo pipefail

case " ${INSTALLER_ACTIVE_PROFILES:-} " in
    *' cli '*) ;;
    *) exit 0 ;;
esac

source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../config/cli" && pwd -P)
target=/usr/local/share/nlzos/cli
for source in "$source_dir"/*; do
    destination=$target/${source##*/}
    if ! cmp -s -- "$source" "$destination"; then
        install -D -m 0644 -- "$source" "$destination"
    fi
done
printf 'CLI defaults are available in %s. Enable them as your user; see the README.\n' "$target"