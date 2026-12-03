#!/bin/bash
set -euo pipefail

if (( EUID == 0 )); then
    if [[ -z ${SUDO_USER:-} || ${SUDO_UID:-0} == 0 ]]; then
        echo 'XDG user directories skipped: no non-root sudo caller.'
        exit 0
    fi
    user_env=(-u XDG_CONFIG_HOME "LC_ALL=${NLZOS_USER_LOCALE:-${LANG:-C}}")
    # sudo may replace XDG_CONFIG_HOME with root's value.
    if [[ ${NLZOS_XDG_CONFIG_HOME:-} == /* ]]; then
        user_env+=("XDG_CONFIG_HOME=$NLZOS_XDG_CONFIG_HOME")
    fi
    exec /usr/bin/sudo -H -u "$SUDO_USER" -- /usr/bin/env "${user_env[@]}" /bin/bash -s < "$0"
fi

config=${XDG_CONFIG_HOME:-$HOME/.config}
if [[ $config != /* ]]; then
    config=$HOME/.config
fi
export XDG_CONFIG_HOME=$config
if [[ -f $config/user-dirs.dirs ]]; then
    echo 'XDG user directories already configured; existing mappings unchanged.'
else
    xdg-user-dirs-update
    if [[ -f $config/user-dirs.dirs ]]; then
        echo 'XDG user directories initialized.'
    else
        echo 'XDG user directories not initialized; check user-dirs.conf.'
    fi
fi