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
    local binary=$1 dir=$2 file=$3 initial=${4:-'{}'}
    if ! command -v "$binary" >/dev/null 2>&1; then
        return 0
    fi
    install -d -m 0755 "$dir"
    if [[ -e $dir/$file ]]; then
        return 0
    fi
    printf '%s\n' "$initial" > "$dir/$file"
    chown "$user:" -- "$dir/$file"
    chmod 0644 -- "$dir/$file"
    printf 'Prepared %s\n' "$dir/$file"
}

prepare chromium /etc/chromium/policies/managed color.json
prepare google-chrome-stable /etc/opt/chrome/policies/managed color.json
prepare google-chrome /etc/opt/chrome/policies/managed color.json
prepare brave /etc/brave/policies/managed color.json
prepare brave-origin /etc/brave/policies/managed color.json

prepare brave /etc/brave/policies/managed brave-privacy.json
prepare brave-origin /etc/brave/policies/managed brave-privacy.json

if command -v brave-origin >/dev/null 2>&1; then
    assets=$(dirname -- "${BASH_SOURCE[0]}")/brave-newtab
    extension_id=fnhmbcmjpfddnnopjafonnhegknhlckd
    extension_dir=/usr/share/nlzos/brave-newtab
    policy_dir=/etc/brave/policies/managed
    install -d -m 0755 "$extension_dir"
    install -m 0644 -- "$assets/newtab.crx" "$assets/updates.xml" "$extension_dir/"
    install -m 0644 -- "$assets/install-policy.json" "$policy_dir/nlzos-newtab.json"
    prepare brave-origin "$policy_dir" nlzos-newtab-color.json \
        "{\"3rdparty\":{\"extensions\":{\"$extension_id\":{}}}}"
fi

echo 'Browser theme: policies and Brave Origin new-tab extension prepared.'
