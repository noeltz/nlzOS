#!/bin/bash
set -euo pipefail

case " ${INSTALLER_ACTIVE_PROFILES:-} " in
    *' desktop '*) ;;
    *) exit 0 ;;
esac

# Chromium-family browsers read their accent color from a managed policy file.
# The desktop user rewrites that file whenever the Noctalia palette changes, so
# create it once here, owned by that user; palette changes then need no
# elevation. Browsers whose policy directory is absent get nothing and are
# skipped.
user=${SUDO_USER:-}
if [[ -z $user ]]; then
    echo 'Browser theme: no invoking user; skipping.'
    exit 0
fi

prepare() {
    local binary=$1 dir=$2
    if ! command -v "$binary" >/dev/null 2>&1; then
        return 0
    fi
    install -d -m 0755 "$dir"
    if [[ -e $dir/color.json ]]; then
        return 0
    fi
    printf '{}\n' > "$dir/color.json"
    chown "$user:" -- "$dir/color.json"
    chmod 0644 -- "$dir/color.json"
    printf 'Prepared %s\n' "$dir/color.json"
}

prepare chromium /etc/chromium/policies/managed
prepare google-chrome-stable /etc/opt/chrome/policies/managed
prepare google-chrome /etc/opt/chrome/policies/managed
prepare brave /etc/brave/policies/managed
prepare brave-origin /etc/brave/policies/managed
prepare microsoft-edge-stable /etc/opt/edge/policies/managed

echo 'Browser theme: color policy files in place; the dotfiles write the palette color.'