#!/bin/bash
# Shared helpers for nlzOS hardware configuration modules (scripts/hardware/*.sh).
# Sourced by each module; not a standalone module and not run by the installer's
# top-level script discovery. Read-only helpers plus a structured result writer.

# profile_active NAME — success when the installer activated the named profile.
profile_active() {
    [[ " ${INSTALLER_ACTIVE_PROFILES:-} " == *" $1 "* ]]
}

# hardware_result PROFILE STATUS DETAIL — append one structured result for the
# installer summary. STATUS is one of:
#   configured unchanged skipped warning reboot login failed
hardware_result() {
    local profile=$1 status=$2 detail=$3
    [[ -n ${INSTALLER_HARDWARE_RESULTS:-} ]] || return 0
    jq -cn --arg p "$profile" --arg s "$status" --arg d "$detail" \
        '{profile:$p, status:$s, detail:$d}' >>"$INSTALLER_HARDWARE_RESULTS"
}

# hardware_cap CAPABILITY — print the tri-state value (true/false/null) from the
# frozen hardware inventory; prints nothing when the inventory is unavailable.
hardware_cap() {
    [[ -n ${INSTALLER_HARDWARE_JSON:-} && -r ${INSTALLER_HARDWARE_JSON:-} ]] || return 0
    jq -r --arg c "$1" '.capabilities[$c]' "$INSTALLER_HARDWARE_JSON" 2>/dev/null
}

# hardware_cap_true CAPABILITY — success only when the capability is proven true.
hardware_cap_true() {
    [[ $(hardware_cap "$1") == "true" ]]
}

# require_packages PKG... — success when every package is installed; otherwise
# record a warning for the calling profile and return nonzero.
require_packages() {
    local profile=$1 missing=() package
    shift
    for package in "$@"; do
        rpm -q "$package" >/dev/null 2>&1 || missing+=("$package")
    done
    if (( ${#missing[@]} )); then
        hardware_result "$profile" skipped "missing packages: ${missing[*]}"
        return 1
    fi
    return 0
}

# write_config_file PATH — install stdin as a root-owned 0644 config drop-in.
# Returns 0 when the file changed, 1 when already correct, 2 when the write failed.
write_config_file() {
    local path=$1 tmp
    tmp=$(mktemp)
    cat > "$tmp"
    if cmp -s -- "$tmp" "$path"; then
        rm -f -- "$tmp"
        return 1
    fi
    if ! install -D -m 0644 -- "$tmp" "$path"; then
        rm -f -- "$tmp"
        return 2
    fi
    rm -f -- "$tmp"
    return 0
}
