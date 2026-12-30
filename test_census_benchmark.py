import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import census_benchmark


class CensusBenchmarkTests(unittest.TestCase):
    def test_fetch_counties_parses_estimates_and_margin_of_error(self):
        header = list(census_benchmark.VARIABLES) + ["state", "county"]
        row = [
            "Example County, Example State",
            "65000",
            "1200",
            "10000",
            "400",
            "50000",
            "800",
            "01",
            "001",
        ]
        payload = [header, row]

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps(payload).encode()

        with patch("census_benchmark.urlopen", return_value=FakeResponse()):
            url, counties = census_benchmark.fetch_counties(2023)

        self.assertIn("B19013_001M", url)
        self.assertEqual(
            counties,
            [
                (
                    2023,
                    "01",
                    "001",
                    "Example County, Example State",
                    65000,
                    1200,
                    10000,
                    400,
                    50000,
                    800,
                )
            ],
        )

    def test_save_counties_replaces_only_the_requested_year(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "census.db"
            row = (
                2023,
                "01",
                "001",
                "Example County",
                65000,
                1200,
                10000,
                400,
                50000,
                800,
            )
            census_benchmark.save_counties(
                db_path, 2023, "https://example.test", [row]
            )
            census_benchmark.save_counties(
                db_path, 2023, "https://example.test", [row]
            )

            with sqlite3.connect(db_path) as db:
                rows = db.execute(
                    "SELECT acs_year, state_fips, county_fips, "
                    "median_household_income, median_household_income_moe "
                    "FROM county_economic_indicators"
                ).fetchall()
            self.assertEqual(rows, [(2023, "01", "001", 65000, 1200)])
            self.assertEqual(db_path.stat().st_mode & 0o777, 0o600)

    def test_rejects_symlink_database(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "target.db"
            target.touch()
            link = Path(directory) / "link.db"
            link.symlink_to(target)
            with self.assertRaises(PermissionError):
                census_benchmark.save_counties(link, 2023, "https://example.test", [])


if __name__ == "__main__":
    unittest.main()
