#!/bin/bash
set -euo pipefail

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
        desktop) NLZOS_DESKTOP=1 ;;
    esac
done

tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cm=(chezmoi --source "$tmp/source" --config "$tmp/chezmoi.toml"
    --cache "$tmp/cache" --persistent-state "$tmp/state" --destination "$HOME")
"${cm[@]}" init --depth 1 https://github.com/noeltz/dotfiles.git >&2
# Older checkouts don't recognize bootstrap and would apply personal files.
if [[ ! -f $tmp/source/.chezmoiignore.tmpl ]]; then
    echo 'The dotfiles default branch does not support bootstrap yet.' >&2
    exit 1
fi
"${cm[@]}" apply --force --exclude=scripts,remove >&2
echo 'Applied bootstrap defaults; chezmoi is not connected'