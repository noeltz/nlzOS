#!/bin/bash
set -euo pipefail

case " ${INSTALLER_ACTIVE_PROFILES:-} " in
    *' desktop '*) ;;
    *) exit 0 ;;
esac

# Chromium-family browsers read managed policies from root-owned directories.
# The desktop user rewrites the palette color files, so create those once here,
# owned by that user; later changes need no elevation. Brave's privacy policy is
# static and stays root-owned, so only the installer can change it. Browsers
# whose policy directory is absent get nothing and are skipped.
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

# Brave's privacy policy is static, so the installer writes the whole file and
# keeps it root-owned; the dotfiles hook only asks running browsers to reload.
privacy='{
  "BraveRewardsDisabled": true,
  "BraveWalletDisabled": true,
  "BraveVPNDisabled": true,
  "BraveAIChatEnabled": false,
  "BraveNewsDisabled": true,
  "BraveTalkDisabled": true,
  "BraveP3AEnabled": false,
  "BraveStatsPingEnabled": false,
  "BraveWebDiscoveryEnabled": false
}'

write_privacy() {
    local binary=$1 file=/etc/brave/policies/managed/brave-privacy.json
    if ! command -v "$binary" >/dev/null 2>&1; then
        return 0
    fi
    if [[ -e $file || -L $file ]]; then
        if [[ -L $file || ! -f $file ]]; then
            printf 'Skipped %s: not a regular file\n' "$file"
            return 0
        fi
        if printf '%s\n' "$privacy" | cmp -s - "$file"; then
            chown root:root -- "$file"
            chmod 0644 -- "$file"
            return 0
        fi
    fi
    install -d -m 0755 "${file%/*}"
    printf '%s\n' "$privacy" > "$file"
    chown root:root -- "$file"
    chmod 0644 -- "$file"
    printf 'Prepared %s\n' "$file"
}

prepare chromium /etc/chromium/policies/managed color.json
prepare google-chrome-stable /etc/opt/chrome/policies/managed color.json
prepare google-chrome /etc/opt/chrome/policies/managed color.json
prepare brave /etc/brave/policies/managed color.json
prepare brave-origin /etc/brave/policies/managed color.json

write_privacy brave
write_privacy brave-origin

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
