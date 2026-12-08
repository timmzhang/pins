#!/bin/sh
# Also runs from stdin. Execute only after the entire function is downloaded.
install_pins() {
    set -eu
    case "$#" in
        0) ;;
        1) [ "$1" = "--claude-hooks" ] || { echo "Usage: install.sh [--claude-hooks]" >&2; return 2; } ;;
        *) echo "Usage: install.sh [--claude-hooks]" >&2; return 2 ;;
    esac
    python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else "Pins requires Python 3.9+")'
    case "$0" in
        *install.sh) source_dir=$(CDPATH= cd -P "$(dirname "$0")" && pwd) ;;
        *)
            source_dir="$HOME/.local/share/pins"
            upstream=https://github.com/timmzhang/pins.git
            if [ ! -e "$source_dir" ] && [ ! -L "$source_dir" ]; then
                mkdir -p "$(dirname "$source_dir")"
                git clone "$upstream" "$source_dir"
            else
                if [ -L "$source_dir" ] || [ ! -d "$source_dir/.git" ] ||
                    [ "$(git -C "$source_dir" config --get remote.origin.url)" != "$upstream" ]; then
                    echo "已有其他来源，保留目录：$source_dir" >&2
                    return 1
                fi
            fi ;;
    esac
    exec python3 "$source_dir/setup_lifecycle.py" install "$@"
}
install_pins "$@"
