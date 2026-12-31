#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"
SEARCH_APP="$REPO_DIR/search_table.py"

if ! command -v python3 >/dev/null 2>&1; then
    printf '%s\n' 'Python 3 is required. Install it from your Termux package repository, then run this script again.' >&2
    exit 1
fi

if [[ ! -f "$SEARCH_APP" ]]; then
    printf 'Search app not found: %s\n' "$SEARCH_APP" >&2
    exit 1
fi

printf '%s\n' 'Starting local-only search at http://127.0.0.1:1081'
printf '%s\n' 'Leave Termux running; enter a password when prompted. Press Ctrl-C to stop.'
exec python3 "$SEARCH_APP"
