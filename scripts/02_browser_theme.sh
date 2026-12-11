#!/bin/bash
set -euo pipefail

case " ${INSTALLER_ACTIVE_PROFILES:-} " in
    *' desktop '*) ;;
    *) exit 0 ;;
esac

# Chromium-family browsers read managed policies from root-owned directories.
# The desktop user rewrites the palette color and Brave privacy policies, so
# create those files once here, owned by that user; later changes need no
# elevation. Browsers whose policy directory is absent get nothing and are
# skipped.
user=${SUDO_USER:-}
if [[ -z $user ]]; then
    echo 'Browser theme: no invoking user; skipping.'
    exit 0
fi

prepare() {
    local binary=$1 dir=$2 file=$3
    if ! command -v "$binary" >/dev/null 2>&1; then
        return 0
    fi
    install -d -m 0755 "$dir"
    if [[ -e $dir/$file ]]; then
        return 0
    fi
    printf '{}\n' > "$dir/$file"
    chown "$user:" -- "$dir/$file"
    chmod 0644 -- "$dir/$file"
    printf 'Prepared %s\n' "$dir/$file"
}

prepare chromium /etc/chromium/policies/managed color.json
prepare google-chrome-stable /etc/opt/chrome/policies/managed color.json
prepare google-chrome /etc/opt/chrome/policies/managed color.json
prepare brave /etc/brave/policies/managed color.json
prepare brave-origin /etc/brave/policies/managed color.json
prepare microsoft-edge-stable /etc/opt/edge/policies/managed color.json

prepare brave /etc/brave/policies/managed brave-privacy.json
prepare brave-origin /etc/brave/policies/managed brave-privacy.json

echo 'Browser theme: policy files in place; the dotfiles write the palette color and Brave privacy policies.'
