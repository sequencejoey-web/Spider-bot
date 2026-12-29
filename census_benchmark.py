#!/usr/bin/env python3
"""Import aggregate county economic indicators from the U.S. Census ACS."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
from urllib.parse import urlencode
from urllib.request import urlopen


DEFAULT_DB_PATH = (
    Path.home() / ".local" / "share" / "spider-bot" / "census-benchmarks.db"
)
API_URL = "https://api.census.gov/data/{year}/acs/acs5"
VARIABLES = (
    "NAME",
    "B19013_001E",
    "B19013_001M",
    "B17001_002E",
    "B17001_002M",
    "B17001_001E",
    "B17001_001M",
)


def build_api_url(year):
    params = {
        "get": ",".join(VARIABLES),
        "for": "county:*",
        "in": "state:*",
    }
    return f"{API_URL.format(year=year)}?{urlencode(params)}"


def census_integer(value):
    if value in ("", "-", None):
        return None
    result = int(value)
    if result < 0:
        return None
    return result


def fetch_counties(year):
    url = build_api_url(year)
    with urlopen(url, timeout=60) as response:
        payload = json.load(response)
    if not isinstance(payload, list) or not payload:
        raise ValueError("Census API returned no tabular data")

    header = payload[0]
    required = list(VARIABLES) + ["state", "county"]
    if header != required:
        raise ValueError(f"Unexpected Census API columns: {header!r}")

    counties = []
    for row in payload[1:]:
        if len(row) != len(required):
            raise ValueError("Census API returned a row with an unexpected length")
        (
            name,
            income,
            income_moe,
            poverty,
            poverty_moe,
            population,
            population_moe,
            state,
            county,
        ) = row
        counties.append(
            (
                year,
                state,
                county,
                name,
                census_integer(income),
                census_integer(income_moe),
                census_integer(poverty),
                census_integer(poverty_moe),
                census_integer(population),
                census_integer(population_moe),
            )
        )
    if not counties:
        raise ValueError("Census API returned no county records")
    return url, counties


def save_counties(db_path, year, source_url, counties):
    db_path = Path(db_path)
    if db_path.is_symlink():
        raise PermissionError(f"Census database must not be a symbolic link: {db_path}")
    db_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)

    with sqlite3.connect(db_path) as db:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS county_economic_indicators (
                acs_year INTEGER NOT NULL,
                state_fips TEXT NOT NULL,
                county_fips TEXT NOT NULL,
                county_name TEXT NOT NULL,
                median_household_income INTEGER,
                median_household_income_moe INTEGER,
                population_below_poverty_estimate INTEGER,
                population_below_poverty_moe INTEGER,
                total_population_estimate INTEGER,
                total_population_moe INTEGER,
                source_url TEXT NOT NULL,
                retrieved_at TEXT NOT NULL,
                PRIMARY KEY (acs_year, state_fips, county_fips)
            )
            """
        )
        retrieved_at = datetime.now(timezone.utc).isoformat()
        db.execute(
            "DELETE FROM county_economic_indicators WHERE acs_year = ?",
            (year,),
        )
        db.executemany(
            """
            INSERT INTO county_economic_indicators (
                acs_year, state_fips, county_fips, county_name,
                median_household_income, median_household_income_moe,
                population_below_poverty_estimate, population_below_poverty_moe,
                total_population_estimate, total_population_moe,
                source_url, retrieved_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [(*county, source_url, retrieved_at) for county in counties],
        )
    os.chmod(db_path, 0o600)


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Import county-level ACS economic estimates into a separate database."
        )
    )
    parser.add_argument(
        "--year", type=int, default=2023, help="ACS 5-year release year"
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help=f"database path (default: {DEFAULT_DB_PATH})",
    )
    args = parser.parse_args()
    source_url, counties = fetch_counties(args.year)
    save_counties(args.db, args.year, source_url, counties)
    print(f"Imported {len(counties)} county records for ACS {args.year} into {args.db}")


if __name__ == "__main__":
    main()
