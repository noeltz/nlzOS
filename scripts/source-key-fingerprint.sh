#!/usr/bin/env bash
# Emit one primary fingerprint from an isolated public-key file.
set -u
set -o pipefail
if [ "$#" -ne 2 ]; then
    printf '%s\n' 'Usage: source-key-fingerprint.sh GNUPG_HOME KEY_FILE' >&2
    exit 2
fi
gpg --batch --no-options --homedir "$1" --with-colons --show-keys "$2" 2>/dev/null |
    awk -F: '
        $1 == "pub" { count++; expect_fingerprint = 1; next }
        $1 == "fpr" && expect_fingerprint { value = $10; expect_fingerprint = 0 }
        END { if (count != 1 || value !~ /^[0-9A-F]+$/ || length(value) < 40) exit 1; print value }
    '
