import io
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import internet_search


class InternetSearchTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "artists.db"

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_rejects_sensitive_queries_without_calling_provider(self):
        with patch("internet_search.urlopen") as open_url:
            with self.assertRaises(internet_search.SearchError) as caught:
                internet_search.search_and_store(
                    self.database, "artists with VA disability ratings", "key"
                )
        self.assertEqual(caught.exception.status_code, 400)
        open_url.assert_not_called()

    def test_requires_api_key(self):
        with self.assertRaises(internet_search.SearchError) as caught:
            internet_search.search_and_store(self.database, "California muralists", "")
        self.assertEqual(caught.exception.status_code, 503)

    def test_rejects_malformed_provider_response(self):
        response = io.BytesIO(json.dumps({"web": []}).encode())
        with patch("internet_search.urlopen", return_value=response):
            with self.assertRaises(internet_search.SearchError) as caught:
                internet_search.search_and_store(
                    self.database, "California muralists", "test-key"
                )
        self.assertEqual(caught.exception.status_code, 502)

    def test_saves_public_results_and_redacts_contact_details(self):
        payload = {
            "web": {
                "results": [
                    {
                        "title": "Jane Doe | Artist Portfolio",
                        "url": "https://example.test/portfolio",
                        "description": (
                            "Painter. Email jane@example.test, call 555-123-4567, "
                            "visit 12 Main Street."
                        ),
                    },
                    {
                        "title": "Veteran artist profile",
                        "url": "https://example.test/private-traits",
                        "description": "Professional artist",
                    },
                    {
                        "title": "Insecure result",
                        "url": "http://example.test/profile",
                        "description": "Professional artist",
                    },
                ]
            }
        }
        response = io.BytesIO(json.dumps(payload).encode())
        with patch("internet_search.urlopen", return_value=response) as open_url:
            results = internet_search.search_and_store(
                self.database, "California muralists", "test-key"
            )

        provider_request = open_url.call_args.args[0]
        self.assertEqual(
            provider_request.get_header("X-subscription-token"), "test-key"
        )
        self.assertEqual(len(results), 1)
        self.assertNotIn("jane@example.test", results[0]["description"])
        self.assertNotIn("555-123-4567", results[0]["description"])
        self.assertNotIn("12 Main Street", results[0]["description"])
        with sqlite3.connect(self.database) as db:
            stored = db.execute(
                "SELECT query, title, url, description FROM web_search_results"
            ).fetchall()
        self.assertEqual(len(stored), 1)
        self.assertEqual(stored[0][0], "California muralists")
        self.assertIn("[contact redacted]", stored[0][3])
        self.assertIn("[address redacted]", stored[0][3])

    def test_repeated_search_updates_result_instead_of_duplicating_it(self):
        payload = {"web": {"results": [{
            "title": "Studio", "url": "https://example.test/studio",
            "description": "Public artist portfolio",
        }]}}
        with patch(
            "internet_search.urlopen",
            return_value=io.BytesIO(json.dumps(payload).encode()),
        ):
            internet_search.search_and_store(self.database, "artist studio", "key")
        with patch(
            "internet_search.urlopen",
            return_value=io.BytesIO(json.dumps(payload).encode()),
        ):
            internet_search.search_and_store(self.database, "artist studio", "key")

        with sqlite3.connect(self.database) as db:
            count = db.execute("SELECT COUNT(*) FROM web_search_results").fetchone()[0]
        self.assertEqual(count, 1)


if __name__ == "__main__":
    unittest.main()
