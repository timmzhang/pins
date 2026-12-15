#!/bin/sh
set -eu
source_dir=$(CDPATH= cd -P "$(dirname "$0")" && pwd)
exec python3 "$source_dir/setup_lifecycle.py" uninstall "$@"
