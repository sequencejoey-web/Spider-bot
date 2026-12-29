# Spider-bot

## Main app

Run `./Main` and sign in as `jojointel` at <http://127.0.0.1:1080>. It reads the
password from `~/.config/spider-bot/app-password`; if that file is absent, it
prompts for a password at startup. Flask is installed into a private user-cache
virtual environment only if missing. The app searches saved artist records,
excludes rows marked `MOCK`, and keeps edits local without remote backups.

## Local artist search

Run `python3 search_table.py` and open <http://127.0.0.1:1081>. The read-only
table searches the local artists database at
`~/.local/share/spider-bot/artists.db` (override with `ARTISTS_DB`) and excludes
rows whose `source` is `MOCK`. Its filters default to age 55, state CA, and VA
benefit Yes; California matches either `CA` or `California`. Search terms match
case-insensitively across saved fields. If `age` or `va_benefit` is missing,
add that column with the main app's `+ Column` control and fill its values.
This page uses only Python's standard library.
The page requires HTTP Basic authentication: username `jojointel`, with a password
entered privately at startup (or supplied through `SEARCH_PASSWORD`); it is
kept in memory only.
The default database directory is restricted to its owner (`0700`) and the
database file to its owner (`0600`) when searched. The workspace itself can
also be restricted locally with `chmod 700` on its root directory.