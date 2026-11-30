#!/usr/bin/env bash
# Run the prepared, read-only target package and source evidence collectors.
set -u
set -o pipefail
export PATH="/usr/sbin:/usr/bin:/sbin:/bin:$PATH"

script_dir=$(cd -- "${BASH_SOURCE[0]%/*}" && pwd -P) || exit 3
package_status=0
brave_status=0

printf '%s\n' '=== Tumbleweed package resolver research ==='
python3 -B "$script_dir/ap-03-package-resolver.py" || package_status=$?

printf '\n%s\n' '=== Brave Origin source evidence ==='
bash "$script_dir/ap-03-brave-source-evidence.sh" || brave_status=$?

printf '\nPackage research exit: %s\nBrave source evidence exit: %s\n' \
    "$package_status" "$brave_status"
if [[ "$package_status" -ne 0 || "$brave_status" -ne 0 ]]; then
    exit 1
fi
exit 0
