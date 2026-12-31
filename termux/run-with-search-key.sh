#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"

read -r -s -p 'Brave Search API key: ' BRAVE_SEARCH_API_KEY
printf '\n'
if [[ -z "$BRAVE_SEARCH_API_KEY" ]]; then
    printf '%s\n' 'A non-empty API key is required.' >&2
    exit 1
fi

export BRAVE_SEARCH_API_KEY
exec "$REPO_DIR/Main"
