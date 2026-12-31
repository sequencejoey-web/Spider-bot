#!/data/data/com.termux/files/usr/bin/sh
set -eu

case "${PREFIX:-}" in
    /data/data/com.termux/files/usr|/data/user/0/com.termux/files/usr)
        ;;
    *)
        printf '%s\n' "Run this installer from Termux." >&2
        exit 1
        ;;
esac

script_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
boot_dir="$HOME/.termux/boot"
config_file="${XDG_CONFIG_HOME:-$HOME/.config}/pwrp/private-connect-id"
if [ ! -s "$config_file" ]; then
    printf 'Create the private connection ID file first: %s\n' "$config_file" >&2
    exit 1
fi

mkdir -p "$boot_dir"
install -m 700 "$script_dir/boot/10-pwrp-connect" "$boot_dir/10-pwrp-connect"
printf 'Installed %s\n' "$boot_dir/10-pwrp-connect"
