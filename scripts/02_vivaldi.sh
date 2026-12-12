#!/bin/bash
set -euo pipefail

# Vivaldi is installed from the official signed RPM, not from a configured
# repository. The RPM's post-install script adds Vivaldi's own update
# repository and signing key; nlzOS leaves that repository enabled so
# zypper dup keeps the browser current between installer runs.
case " ${INSTALLER_ACTIVE_PROFILES:-} " in
    *' desktop '*) ;;
    *) exit 0 ;;
esac

fail() {
    printf 'Vivaldi: %s\n' "$*" >&2
    exit 1
}

case $(uname -m) in
    x86_64 | aarch64) arch=$(uname -m) ;;
    *) fail "Vivaldi publishes Linux RPMs only for x86_64 and aarch64, not $(uname -m)." ;;
esac

command -v curl >/dev/null 2>&1 || fail 'curl is required.'

# The RPM version is the authoritative installed state; a user-level launcher
# in ~/.local/bin could shadow the binary name on PATH.
installed_version() {
    rpm -q --queryformat '%{VERSION}-%{RELEASE}' vivaldi-stable 2>/dev/null
}

at_least() {
    [[ $1 == "$2" ]] && return 0
    [[ $(printf '%s\n%s\n' "$1" "$2" | sort -V | tail -n 1) == "$1" ]]
}

# The desktop user rewrites the palette color, so the file is handed over
# once here; this module runs after 02_browser_theme.sh, which only prepares
# browsers that are already installed.
prepare_policy() {
    local user=${SUDO_USER:-} dir=/etc/opt/vivaldi/policies/managed
    if [[ -z $user ]]; then
        printf 'Vivaldi: no invoking user; palette policy file not prepared.\n'
        return 0
    fi
    install -d -m 0755 -- "$dir"
    if [[ -e $dir/color.json ]]; then
        return 0
    fi
    printf '{}\n' > "$dir/color.json"
    chown "$user:" -- "$dir/color.json"
    chmod 0644 -- "$dir/color.json"
    printf 'Prepared %s\n' "$dir/color.json"
}

# The download page lists every platform build; take the matching RPM link
# so the version always reflects what Vivaldi currently ships as stable.
download_page=https://vivaldi.com/download/
page=$(curl -fsSL --proto '=https' --tlsv1.2 "$download_page") ||
    fail 'could not read the official download page.'
url=$(grep -oE "https://downloads\.vivaldi\.com/stable/vivaldi-stable-[0-9.]+-1\.$arch\.rpm" <<<"$page" |
    head -n 1) || true
[[ -n $url ]] || fail "could not find the current stable $arch RPM on $download_page."

version=${url##*/vivaldi-stable-}
version=${version%-1.$arch.rpm}
target=$version-1

if current=$(installed_version) && at_least "$current" "$target"; then
    prepare_policy
    printf 'Vivaldi %s already installed (latest %s).\n' "$current" "$version"
    exit 0
fi

tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
rpm_file=$tmp/${url##*/}

printf 'Vivaldi: installing %s from %s.\n' "$version" "$url"
curl -fsSL --proto '=https' --tlsv1.2 "$url" -o "$rpm_file" ||
    fail 'could not download the official RPM.'
# Vivaldi rotates signing keys, so import the published key on every run.
curl -fsSL --proto '=https' --tlsv1.2 \
    https://repo.vivaldi.com/stable/linux_signing_key.pub -o "$tmp/signing-key.pub" ||
    fail 'could not download the official signing key.'
rpm --import "$tmp/signing-key.pub"
rpm --checksig -- "$rpm_file" >/dev/null ||
    fail 'GPG signature verification failed; refusing to install.'
zypper --non-interactive install -- "$rpm_file"

current=$(installed_version) || fail 'installation finished but vivaldi-stable is not installed.'
[[ $current == "$target" ]] || fail "expected $target, found $current."
prepare_policy
printf 'Vivaldi %s installed; updates come from the vivaldi repository the package added.\n' "$version"
