import json
import re
import sqlite3
from urllib.error import HTTPError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen


SEARCH_URL = "https://api.search.brave.com/res/v1/web/search"
MAX_QUERY_LENGTH = 250
MAX_RESULTS = 10

SENSITIVE_ATTRIBUTES = (
    r"age|aged|older|younger|male|female|men|women|gender|"
    r"veterans?|va\s+(?:disability\s+)?rating|disability|income|salary|"
    r"wealth|net\s+worth|credit(?:\s+score)?|"
    r"medical|health|born|birth\s+date|under\s+\d{1,3}|over\s+\d{1,3}"
)
SENSITIVE_RESULTS = re.compile(
    rf"\b(?:{SENSITIVE_ATTRIBUTES})\b", re.IGNORECASE
)
SENSITIVE_QUERY = re.compile(
    rf"\b(?:{SENSITIVE_ATTRIBUTES}|address|phone|email)\b",
    re.IGNORECASE,
)
EMAIL = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
PHONE = re.compile(
    r"(?<!\w)(?:\+?1[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}(?!\w)"
)
STREET_ADDRESS = re.compile(
    r"\b\d{1,6}\s+(?:[\w.'-]+\s+){0,5}"
    r"(?:street|st|avenue|ave|road|rd|boulevard|blvd|drive|dr|lane|ln)\b",
    re.IGNORECASE,
)


class SearchError(Exception):
    def __init__(self, message, status_code):
        super().__init__(message)
        self.status_code = status_code


def ensure_schema(database):
    with sqlite3.connect(database) as db:
        db.execute(
            """CREATE TABLE IF NOT EXISTS web_search_results (
                id INTEGER PRIMARY KEY,
                query TEXT NOT NULL,
                title TEXT NOT NULL,
                url TEXT NOT NULL,
                description TEXT NOT NULL,
                saved_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(query, url)
            )"""
        )


def _redact(text):
    text = EMAIL.sub("[contact redacted]", text)
    text = PHONE.sub("[contact redacted]", text)
    return STREET_ADDRESS.sub("[address redacted]", text)


def _normalize_results(payload):
    web = payload.get("web")
    if not isinstance(web, dict) or not isinstance(web.get("results"), list):
        raise SearchError("The search provider returned an invalid response.", 502)
    items = web["results"]
    results = []
    for item in items:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        description = str(item.get("description") or "").strip()
        url = str(item.get("url") or "").strip()
        try:
            parsed_url = urlsplit(url)
        except ValueError:
            continue
        if (not title or parsed_url.scheme != "https" or not parsed_url.netloc
                or SENSITIVE_RESULTS.search(f"{title} {description} {url}")
                or EMAIL.search(url) or PHONE.search(url)
                or STREET_ADDRESS.search(url)):
            continue
        results.append({
            "title": _redact(title)[:300],
            "url": url[:2000],
            "description": _redact(description)[:1200],
        })
        if len(results) >= MAX_RESULTS:
            break
    return results


def search_and_store(database, query, api_key):
    if not isinstance(query, str):
        raise SearchError("Enter a text search query.", 400)
    query = query.strip()
    if not query or len(query) > MAX_QUERY_LENGTH:
        raise SearchError(
            f"Query must be between 1 and {MAX_QUERY_LENGTH} characters.", 400
        )
    if SENSITIVE_QUERY.search(query):
        raise SearchError(
            "Search public artist work or professional pages; searches for "
            "sensitive personal traits or contact details aren't supported.",
            400,
        )
    if not api_key:
        raise SearchError(
            "Internet search is not configured. Set BRAVE_SEARCH_API_KEY in Termux.",
            503,
        )

    url = SEARCH_URL + "?" + urlencode({"q": query, "count": MAX_RESULTS})
    request = Request(url, headers={
        "Accept": "application/json",
        "X-Subscription-Token": api_key,
    })
    try:
        with urlopen(request, timeout=20) as response:
            payload = json.load(response)
    except HTTPError as error:
        raise SearchError(
            f"Brave Search returned HTTP {error.code}. Check the API key and quota.",
            502,
        ) from error
    except OSError as error:
        raise SearchError("Could not reach the Internet search provider.", 502) from error
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise SearchError("The search provider returned an invalid response.", 502) from error

    if not isinstance(payload, dict):
        raise SearchError("The search provider returned an invalid response.", 502)
    results = _normalize_results(payload)
    ensure_schema(database)
    with sqlite3.connect(database) as db:
        db.executemany(
            """INSERT INTO web_search_results (query, title, url, description)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(query, url) DO UPDATE SET
                   title = excluded.title,
                   description = excluded.description,
                   saved_at = CURRENT_TIMESTAMP""",
            [
                (query, result["title"], result["url"], result["description"])
                for result in results
            ],
        )
    return results
