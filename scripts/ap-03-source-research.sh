#!/usr/bin/env bash
# Run detailed approved-source evidence and resolver checks; save the full report
# beside the workspace so it can be reviewed without copying terminal output.
set -u
export PATH="/usr/sbin:/usr/bin:/sbin:/bin:$PATH"

if [[ ! -t 0 ]]; then
    printf '%s\n' 'Run this command in the laptop terminal so sudo can authorize there.' >&2
    exit 3
fi

script_dir=$(cd -- "${BASH_SOURCE[0]%/*}" && pwd -P) || exit 3
workspace_dir=$(cd -- "$script_dir/../.." && pwd -P) || exit 3
report="$workspace_dir/ap-03-source-resolution.local.txt"

printf 'Running read-only source checks; metadata caches may be updated. Full report: %s\n' "$report"
python3 -B "$script_dir/ap-03-source-resolver.py" >"$report" 2>&1
result=$?
if [[ "$result" -ne 0 ]]; then
    printf 'Source research stopped (exit %s). Full report: %s\n' "$result" "$report"
    exit "$result"
fi

printf 'Source research finished. Full report: %s\n' "$report"
