#!/usr/bin/env bash
# Run the nlzOS preflight and desktop installation from an interactive terminal.
set -u

python_bin=$(command -v python3 2>/dev/null) || python_bin=''
if [[ -z $python_bin || ! -x $python_bin ]] ||
   ! "$python_bin" -B -c 'import sys; assert sys.version_info >= (3, 11); import tomllib' >/dev/null 2>&1; then
    printf '%s\n' 'Python 3.11 or newer with tomllib is required. Install it from the official openSUSE Tumbleweed repositories, then repeat this command.' >&2
    exit 3
fi

case ${BASH_SOURCE[0]} in
    */*) script_dir=${BASH_SOURCE[0]%/*} ;;
    *) script_dir=. ;;
esac
script_dir=$(cd -- "$script_dir" && pwd -P) || {
    printf '%s\n' 'Cannot locate the installer directory.' >&2
    exit 3
}
exec "$python_bin" -B "$script_dir/main.py" "$@"
