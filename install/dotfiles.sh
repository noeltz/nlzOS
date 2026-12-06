#!/bin/bash
set -euo pipefail
unset NLZOS_DESKTOP_SHELL

repo=${1:?Provide a dotfiles repository URL followed by the installer profiles}
shift

cd -- "$HOME"
source_dir=$(chezmoi source-path)
if [[ -d $source_dir ]]; then
    echo 'Skipped: chezmoi source already exists'
    exit 0
fi

export NLZOS_DOTFILES_PROFILE=bootstrap NLZOS_CLI=0 NLZOS_DESKTOP=0
for profile; do
    case $profile in
        cli) NLZOS_CLI=1 ;;
        desktop) NLZOS_DESKTOP=1; export NLZOS_DESKTOP_SHELL=noctalia ;;
    esac
done

tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cm=(chezmoi --source "$tmp/source" --config "$tmp/chezmoi.toml"
    --cache "$tmp/cache" --persistent-state "$tmp/state" --destination "$HOME")
if ! GIT_TERMINAL_PROMPT=0 git clone --depth 1 -- "$repo" "$tmp/source" </dev/null >&2; then
    echo 'Skipped: could not clone dotfiles repository'
    exit 0
fi

source_root=$tmp/source
if [[ -f $source_root/.chezmoiroot ]]; then
    if ! source_root=$(realpath -e -- "$source_root/$(cat "$source_root/.chezmoiroot")") ||
        [[ $source_root != "$tmp/source" && $source_root != "$tmp/source/"* ]] || [[ ! -d $source_root ]]; then
        echo 'Skipped: invalid .chezmoiroot'
        exit 0
    fi
fi

marker=$(find "$source_root" -maxdepth 1 ! -name '.chezmoiroot' \
    \( -name '.chezmoi*' -o -name 'dot_*' -o -name '*_dot_*' \) -print -quit)
if [[ -z $marker ]]; then
    echo 'Skipped: no recognizable chezmoi source entries'
    exit 0
fi
if ! "${cm[@]}" init </dev/null >&2 ||
    ! targets=$("${cm[@]}" managed --exclude=scripts,remove </dev/null) || [[ -z $targets ]]; then
    echo 'Skipped: chezmoi preflight found no usable managed targets'
    exit 0
fi

"${cm[@]}" apply --force --exclude=remove </dev/null >&2
echo 'Applied bootstrap defaults; chezmoi is not connected'
