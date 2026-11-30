#!/usr/bin/env bash
# Read-only Brave Origin source evidence; never adds a repo or imports a system key.
set -u
set -o pipefail
export PATH="/usr/sbin:/usr/bin:/sbin:/bin:$PATH"

for tool in curl gpg awk sort mktemp tr sha256sum; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        printf 'Missing required tool: %s\n' "$tool" >&2
        exit 3
    fi
done

umask 077
work=$(mktemp -d) || exit 3
trap 'rm -rf -- "$work"' EXIT
mkdir -m 700 "$work/gnupg" || exit 3

repo_file='https://brave-browser-rpm-release.s3.brave.com/brave-browser.repo'
reference_key='https://brave-browser-rpm-release.s3.brave.com/brave-core.asc'
official_page='https://brave.com/signing-keys/'
approved_fingerprint='DBF1A116C220B8C7164F98230686B78420038257'
repo_file_path="$work/brave-browser.repo"
key_path="$work/brave-core.asc"

fetch() {
    curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' \
        --connect-timeout 5 --max-time 30 --output "$2" -- "$1"
}

printf '%s\n' 'Read-only Brave Origin source evidence; no repository or system key changes.'
if ! fetch "$repo_file" "$repo_file_path"; then
    printf '%s\n' 'Could not retrieve the official Brave repo file.' >&2
    exit 3
fi

repo_id=$(awk '/^\[brave-browser\][[:space:]]*$/ {count++} END {if (count == 1) print "yes"}' "$repo_file_path")
enabled=$(awk -F= '$1 == "enabled" {count++; value=$2} END {if (count == 1) print value}' "$repo_file_path" | tr -d '\r')
gpgcheck=$(awk -F= '$1 == "gpgcheck" {count++; value=$2} END {if (count == 1) print value}' "$repo_file_path" | tr -d '\r')
gpgkey=$(awk -F= '$1 == "gpgkey" {count++; value=$2} END {if (count == 1) print value}' "$repo_file_path" | tr -d '\r')
baseurl=$(awk -F= '$1 == "baseurl" {count++; value=$2} END {if (count == 1) print value}' "$repo_file_path" | tr -d '\r')
if [[ "$repo_id" != yes || "$enabled" != 1 || "$gpgcheck" != 1 ||
      "$gpgkey" != "$reference_key" ||
      "$baseurl" != 'https://brave-browser-rpm-release.s3.brave.com/$basearch' ]]; then
    printf '%s\n' 'Repo file fields differ from the documented Release-channel configuration; stop for review.' >&2
    cat "$repo_file_path" >&2
    exit 3
fi
printf 'Repository ID: brave-browser\nGPG check: enabled\nKey URL: %s\n' "$gpgkey"

if ! fetch "$reference_key" "$key_path"; then
    printf '%s\n' 'Could not retrieve the Release-channel key file.' >&2
    exit 3
fi

# Full primary fingerprints derived from the key blocks on Brave's signing page.
expected_fingerprints=$(printf '%s\n' \
    DBF1A116C220B8C7164F98230686B78420038257 \
    47D32A74E9A9E013A4B4926C68D513D36A73CD96 \
    B2A3DCA350E67256740DF904DE4EC67BE4B0DCA0 | sort)
if ! gpg --batch --no-options --homedir "$work/gnupg" --with-colons --show-keys "$key_path" \
        >"$work/key.colons" 2>"$work/key.error"; then
    printf '%s\n' 'Could not inspect Brave key material.' >&2
    cat "$work/key.error" >&2
    exit 3
fi
actual_fingerprints=$(awk -F: '$1 == "pub" {pub++} $1 == "fpr" {print $10} END {if (pub != 3) exit 1}' \
    "$work/key.colons" | sort) || {
    printf '%s\n' 'The Brave key file does not contain exactly three primary keys.' >&2
    exit 3
}
if [[ "$actual_fingerprints" != "$expected_fingerprints" ]]; then
    printf '%s\n' 'The key file does not match the three fingerprints on the official Brave signing page.' >&2
    printf 'Observed:\n%s\n' "$actual_fingerprints" >&2
    exit 3
fi
printf 'Release-channel key fingerprints match %s.\n%s\n' "$official_page" "$actual_fingerprints"

metadata_url='https://brave-browser-rpm-release.s3.brave.com/x86_64/repodata/repomd.xml'
signature_url="${metadata_url}.asc"
if ! fetch "$metadata_url" "$work/repomd.xml"; then
    printf '%s\n' 'Could not retrieve Brave x86_64 repomd.xml.' >&2
    exit 3
fi
repomd_sha256=$(sha256sum "$work/repomd.xml" | awk '{print $1}')
printf 'repomd SHA-256: %s\n' "$repomd_sha256"
if ! fetch "$signature_url" "$work/repomd.xml.asc"; then
    printf '%s\n' 'Could not retrieve a detached signature for Brave repomd.xml.' >&2
    exit 3
fi

if ! gpg --batch --no-options --homedir "$work/gnupg" --import "$key_path" \
        >"$work/import.out" 2>"$work/import.err"; then
    printf '%s\n' 'Could not load the already-compared keys into the temporary keyring.' >&2
    cat "$work/import.err" >&2
    exit 3
fi
if ! gpg --batch --no-options --homedir "$work/gnupg" --status-fd=1 \
        --verify "$work/repomd.xml.asc" "$work/repomd.xml" >"$work/verify.out" 2>&1; then
    printf '%s\n' 'Brave repository metadata signature did not verify.' >&2
    cat "$work/verify.out" >&2
    exit 3
fi
verified_fingerprints=$(awk '
    /^\[GNUPG:\] VALIDSIG / {
        signatures++
        for (i=3; i<=NF; i++) if (length($i) == 40 && $i ~ /^[0-9A-F]+$/) print $i
    }
    END {if (signatures != 1) exit 1}
' "$work/verify.out") || {
    printf '%s\n' 'Metadata signature verification returned an ambiguous signer result.' >&2
    cat "$work/verify.out" >&2
    exit 3
}
verified_release_fingerprint=
while IFS= read -r fingerprint; do
    if printf '%s\n' "$expected_fingerprints" | awk -v f="$fingerprint" '$0 == f {found=1} END {exit !found}'; then
        verified_release_fingerprint="$fingerprint"
        break
    fi
done <<< "$verified_fingerprints"
if [[ -z "$verified_release_fingerprint" ]]; then
    printf '%s\n' 'The valid metadata signer is not one of Brave’s published Release-channel keys.' >&2
    cat "$work/verify.out" >&2
    exit 3
fi
if [[ "$verified_release_fingerprint" != "$approved_fingerprint" ]]; then
    printf 'Brave metadata signer differs from the confirmed manifest binding: %s\n' \
        "$verified_release_fingerprint" >&2
    exit 3
fi
printf 'Brave repomd.xml signature verified. Release key: %s\n' "$verified_release_fingerprint"
printf '%s\n' 'RPM signature and package-resolution checks remain separate. No source was added.'
