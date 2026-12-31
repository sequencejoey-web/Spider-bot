#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

case "${PREFIX:-}" in
    /data/data/com.termux/files/usr|/data/user/0/com.termux/files/usr)
        ;;
    *)
        printf '%s\n' "Run this script from Termux." >&2
        exit 1
        ;;
esac

if ! command -v pwrp >/dev/null 2>&1; then
    printf '%s\n' "pwrp is not installed or is not in Termux's PATH." >&2
    exit 1
fi

script_dir=$(cd -- "$(dirname -- "$0")" && pwd)
config_dir="${XDG_CONFIG_HOME:-$HOME/.config}/pwrp"
config_file="$config_dir/private-connect-id"
connection_id=

if [[ -s "$config_file" ]]; then
    IFS= read -r connection_id < "$config_file" || true
fi

if [[ -z "$connection_id" ]]; then
    if [[ ! -t 0 ]]; then
        printf 'Enter the private connection ID interactively, or create %s first.\n' "$config_file" >&2
        exit 1
    fi

    read -r -s -p "Private connection ID: " connection_id
    printf '\n'
    if [[ -z "$connection_id" ]]; then
        printf '%s\n' "The connection ID cannot be empty." >&2
        exit 1
    fi

    umask 077
    mkdir -p "$config_dir"
    printf '%s\n' "$connection_id" > "$config_file"
    chmod 600 "$config_file"
fi

sh "$script_dir/install-boot.sh"
printf '%s\n' "Starting the personal workspace connection..."
exec pwrp private connect "$connection_id" --workspace personal
