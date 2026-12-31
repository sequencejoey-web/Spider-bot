# Spider-bot

## Main app

Run `./Main` and sign in as `jojointel` at the port printed at startup (starting
at `1080`). The app listens on all network interfaces and selects the next
available port if `1080` is occupied. Internet access also requires the host
firewall and any network router to allow that port. The app uses HTTP without
TLS; do not expose it directly to the public internet. Put it behind an HTTPS
reverse proxy and firewall before allowing remote access. The app prints a
password derived from a private, install-specific key in
`~/.config/spider-bot/app-password-key`; the password stays valid for the
local calendar day and rotates at midnight. Set `APP_PASSWORD` to override
rotation. Flask is installed into a private user-cache virtual environment
only if missing. The app searches saved artist records, excludes rows marked
`MOCK`, and keeps edits local without remote backups.

### Internet search

The main page also searches public artist and professional pages through the
Brave Search API. Create a Brave Search API key, then run this from the
repository in Termux:

```sh
./termux/run-with-search-key.sh
```

The script prompts for the key without displaying or saving it, then starts
`Main` with the key available to the app process.

Use the **Search Internet** field. Up to 10 public results per query are stored
in the `web_search_results` table in `artists.db`, separately from artist
records; repeat searches update matching links rather than duplicating them.
The search excludes queries/results focused on sensitive personal traits or
contact details, and redacts contact details found in result descriptions.
Only public professional information is supported.

## Local artist search

Run `python3 search_table.py` and open <http://127.0.0.1:1081>; keep the server
running while using the page. The `.db` file is data, not a command to run.
The read-only table searches the local artists database at
`~/.local/share/spider-bot/artists.db` (override with `ARTISTS_DB`) and excludes
rows whose `source` is `MOCK`. All saved records load automatically when the
page opens; optional filters can narrow the results. California matches either
`CA` or `California`. Search terms match case-insensitively across saved fields.
The main app adds missing `age`, `gender`, and `va_rating` columns at startup
without replacing existing rows; fill those fields before expecting matches.
This page uses only Python's standard library.
The page requires HTTP Basic authentication: username `jojointel`, with a password
entered privately at startup (or supplied through `SEARCH_PASSWORD`); it is
kept in memory only.
The default database directory is restricted to its owner (`0700`) and the
database file to its owner (`0600`) when searched. The workspace itself can
also be restricted locally with `chmod 700` on its root directory.

## Aggregate Census benchmark

Run `python3 census_benchmark.py` to download county-level estimates from the
U.S. Census Bureau's 2023 American Community Survey (ACS) 5-year API. The
import stores median household income, poverty-population estimates, total
population estimates, and each estimate's margin of error in a separate
`~/.local/share/spider-bot/census-benchmarks.db` database. Select another ACS
release with `--year YEAR` or another database path with `--db PATH`.

These are population-level estimates, not individual income, credit scores,
wealth, or collateral. They can support exploratory comparisons between
geographies, but cannot establish an individual's financial characteristics
or prove a causal relationship. Keep them separate from candidate records and
do not use geographic averages to infer an individual's creditworthiness.
