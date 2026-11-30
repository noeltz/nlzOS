#!/usr/bin/env bash
# Fetch public AP-01 source evidence without modifying the host keyring or repositories.
set -u
set -o pipefail
export PATH="/usr/sbin:/usr/bin:/sbin:/bin:$PATH"
for tool in curl gpg mktemp awk sha256sum; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        printf 'Missing required tool: %s\n' "$tool" >&2
        exit 1
    fi
done
umask 077
tmpdir=$(mktemp -d) || exit 1
trap 'rm -rf -- "$tmpdir"' EXIT
script_dir=$(cd -- "${BASH_SOURCE[0]%/*}" && pwd -P) || exit 1
fingerprint_helper="$script_dir/source-key-fingerprint.sh"
approved_fingerprint='0AB84258D6548122BBE6231F4691CFF5A73F311C'

failures=0
for project in dms dux-repo; do
    printf '\n=== home:duxlabs-dev:%s ===\n' "$project"
    base="https://download.opensuse.org/repositories/home:/duxlabs-dev:/$project/openSUSE_Tumbleweed"
    reference="https://build.opensuse.org/projects/home:duxlabs-dev/signing_keys/download?kind=gpg"
    printf 'Repository: %s\nOBS reference: %s\n' "$base" "$reference"
    work="$tmpdir/$project"
    mkdir -p "$work/gnupg"
    if ! curl -fsSL --max-time 30 "$base/repodata/repomd.xml.key" -o "$work/repo.key"; then
        printf '%s\n' 'Repository key unavailable.'
        failures=$((failures + 1))
        continue
    fi
    printf '%s\n' 'Repository key fingerprints:'
    if ! gpg --batch --no-options --homedir "$work/gnupg" --show-keys --with-fingerprint "$work/repo.key"; then
        failures=$((failures + 1))
        continue
    fi
    if curl -fsSL --max-time 30 "$reference" -o "$work/obs.key"; then
        printf '%s\n' 'OBS signing-key reference fingerprints:'
        if ! gpg --batch --no-options --homedir "$work/gnupg" --show-keys --with-fingerprint "$work/obs.key"; then
            printf '%s\n' 'OBS response is not a readable public key.'
            failures=$((failures + 1))
        elif repo_fpr=$(bash "$fingerprint_helper" "$work/gnupg" "$work/repo.key") && \
             obs_fpr=$(bash "$fingerprint_helper" "$work/gnupg" "$work/obs.key") && \
             [ "$repo_fpr" = "$obs_fpr" ] && [ "$repo_fpr" = "$approved_fingerprint" ]; then
            printf '%s\n' 'Repository, OBS reference and confirmed manifest fingerprints match.'
        else
            printf '%s\n' 'Fingerprint mismatch or ambiguous key input; do not use this source.'
            failures=$((failures + 1))
        fi
    else
        printf '%s\n' 'OBS public-key reference unavailable; a separate authenticated reference is still required.'
        failures=$((failures + 1))
    fi
    if ! curl -fsSL --max-time 30 "$base/repodata/repomd.xml" -o "$work/repomd.xml" || \
       ! curl -fsSL --max-time 30 "$base/repodata/repomd.xml.asc" -o "$work/repomd.xml.asc"; then
        printf '%s\n' 'Could not download current metadata and detached signature.'
        failures=$((failures + 1))
    else
        repomd_sha256=$(sha256sum "$work/repomd.xml" | awk '{print $1}')
        printf 'repomd SHA-256: %s\n' "$repomd_sha256"
        if gpg --batch --no-options --homedir "$work/gnupg" --import "$work/repo.key" && \
           gpg --batch --no-options --homedir "$work/gnupg" --verify "$work/repomd.xml.asc" "$work/repomd.xml"; then
            printf '%s\n' 'Metadata signature verified against the downloaded repository key.'
        else
            printf '%s\n' 'Metadata signature verification did not succeed.'
            failures=$((failures + 1))
        fi
    fi
done
printf '\n%s\n' 'Evidence only: no repository was added, no system key was imported and no package was installed.'
if [ "$failures" -ne 0 ]; then
    printf 'Unresolved checks: %s\n' "$failures"
    exit 1
fi
