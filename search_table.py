#!/usr/bin/env python3
import base64
import getpass
import hmac
import json
import os
import sqlite3
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit


DEFAULT_DB_PATH = Path.home() / ".local" / "share" / "spider-bot" / "artists.db"
DB_PATH = Path(os.environ.get("ARTISTS_DB", DEFAULT_DB_PATH))
HOST = "127.0.0.1"
PORT = 1081

PAGE = """<!doctype html>
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Artist search</title>
<style>
body{font-family:sans-serif;margin:1rem}
table{border-collapse:collapse}
td,th{border:1px solid #999;padding:6px;min-width:90px;text-align:left}
div{overflow:auto}
form{display:flex;flex-wrap:wrap;gap:8px;align-items:end}
label{display:grid;gap:3px}
input,select,button{padding:7px}
</style>
<h1>Artist search</h1>
<form id="search" role="search">
  <label>Keywords<input id="query" type="search" placeholder="Name, medium, etc."></label>
  <label>Age over<input id="age" type="number" min="0"></label>
  <label>Gender<select id="gender">
    <option value="" selected>Any</option><option value="male">Male</option>
  </select></label>
  <label>State<input id="state" maxlength="2"></label>
  <label>VA rating at least<input id="va" type="number" min="0" max="100"></label>
  <button>Search</button>
  <button type="button" onclick="clearSearch()">Clear</button>
</form>
<p>All saved artist records load automatically. Filters are optional; California matches CA or California.</p>
<p id="status" aria-live="polite"></p>
<div><table id="results"></table></div>
<script>
const $=id=>document.getElementById(id);
async function search(){
  const params=new URLSearchParams({q:$('query').value.trim(),age_min:$('age').value,
    gender:$('gender').value,state:$('state').value.trim(),va_min:$('va').value});
  const response=await fetch('/api/search?'+params);
  const result=await response.json();
  const table=$('results');
  table.replaceChildren();
  if(!response.ok){
    $('status').textContent=result.error||'Search failed';
    return;
  }
  const header=table.insertRow();
  result.columns.forEach(column=>{
    const cell=header.insertCell();
    cell.textContent=column;
  });
  if(!result.rows.length){
    const cell=table.insertRow().insertCell();
    cell.colSpan=Math.max(result.columns.length,1);
    cell.textContent='No matching records';
  }else{
    result.rows.forEach(record=>{
      const row=table.insertRow();
      result.columns.forEach(column=>{
        const cell=row.insertCell();
        cell.textContent=record[column]??'';
      });
    });
  }
  $('status').textContent=result.rows.length+' matching records';
}
$('search').addEventListener('submit',event=>{
  event.preventDefault();
  search().catch(error=>$('status').textContent=error.message);
});
function clearSearch(){
  $('query').value='';
  $('age').value='';
  $('gender').value='';
  $('state').value='';
  $('va').value='';
  search().catch(error=>$('status').textContent=error.message);
}
search().catch(error=>$('status').textContent=error.message);
</script>
"""


class SearchFilterError(ValueError):
    pass


def number(value):
    digits = "".join(character for character in str(value or "").split(".")[0]
                     if character.isdigit())
    return int(digits or 0)


def search_rows(query, age_min, gender, state, va_min):
    if DB_PATH.is_symlink():
        raise PermissionError(f"Artists database must not be a symbolic link: {DB_PATH}")
    if not DB_PATH.is_file():
        raise FileNotFoundError(f"Artists database not found: {DB_PATH}")

    if DB_PATH == DEFAULT_DB_PATH:
        DB_PATH.parent.chmod(0o700)
    DB_PATH.chmod(0o600)

    uri = f"file:{quote(str(DB_PATH), safe='/')}?mode=ro"
    with sqlite3.connect(uri, uri=True) as db:
        db.row_factory = sqlite3.Row
        columns = [row["name"] for row in db.execute("PRAGMA table_info(artists)")]
        if not columns:
            raise sqlite3.DatabaseError("Artists table not found")
        requested = set()
        if age_min:
            requested.add("age")
        if gender:
            requested.add("gender")
        if state:
            requested.add("state")
        if va_min:
            requested.add("va_rating")
        missing = sorted(requested.difference(columns))
        if missing:
            raise SearchFilterError(
                "Add these columns in the main table before filtering: "
                + ", ".join(missing)
            )
        source_filter = " WHERE upper(coalesce(source, '')) <> 'MOCK'" if "source" in columns else ""
        rows = [dict(row) for row in db.execute(
            "SELECT * FROM artists" + source_filter + " ORDER BY name COLLATE NOCASE"
        )]

    if age_min:
        if not age_min.isdigit():
            raise SearchFilterError("Age must be a whole number")
        rows = [row for row in rows if number(row.get("age")) > int(age_min)]

    gender = gender.strip().casefold()
    if gender == "male":
        rows = [row for row in rows
                if str(row.get("gender") or "").strip().casefold() in {"m", "male"}]
    elif gender:
        raise SearchFilterError("Gender must be male or blank")

    state = state.strip().casefold()
    if state:
        aliases = {"ca": {"ca", "california"}, "california": {"ca", "california"}}
        wanted = aliases.get(state, {state})
        rows = [row for row in rows
                if str(row.get("state") or "").strip().casefold() in wanted]

    va_min = va_min.strip()
    if va_min:
        if not va_min.isdigit() or not 0 <= int(va_min) <= 100:
            raise SearchFilterError("VA rating must be a whole number from 0 to 100")
        rows = [row for row in rows if number(row.get("va_rating")) >= int(va_min)]

    terms = query.casefold().split()
    if terms:
        rows = [
            row for row in rows
            if all(
                term in " ".join(
                    str(value or "").casefold()
                    for column, value in row.items()
                    if column != "id"
                )
                for term in terms
            )
        ]
    return columns, rows


def prompt_password():
    password = os.environ.get("SEARCH_PASSWORD")
    if password is None:
        password = getpass.getpass("Choose a search password: ")
    if not password:
        raise RuntimeError("A non-empty search password is required")
    return password


PASSWORD = prompt_password()


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, content_type, body):
        body = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def authorized(self):
        expected = "Basic " + base64.b64encode(
            f"jojointel:{PASSWORD}".encode("utf-8")
        ).decode("ascii")
        return hmac.compare_digest(self.headers.get("Authorization", ""), expected)

    def do_GET(self):
        if not self.authorized():
            self.send_response(401)
            self.send_header("WWW-Authenticate", 'Basic realm="Artist search"')
            self.send_header("Content-Length", "0")
            self.end_headers()
            return

        request = urlsplit(self.path)
        if request.path == "/":
            self.respond(200, "text/html; charset=utf-8", PAGE)
            return
        if request.path != "/api/search":
            self.respond(404, "application/json; charset=utf-8", '{"error":"Not found"}')
            return

        params = parse_qs(request.query)
        query = params.get("q", [""])[0].strip()
        age_min = params.get("age_min", [""])[0].strip()
        gender = params.get("gender", [""])[0].strip()
        state = params.get("state", [""])[0].strip()
        va_min = params.get("va_min", [""])[0].strip()
        try:
            columns, rows = search_rows(query, age_min, gender, state, va_min)
        except SearchFilterError as error:
            body = json.dumps({"error": str(error)})
            self.respond(400, "application/json; charset=utf-8", body)
            return
        except (OSError, sqlite3.Error) as error:
            body = json.dumps({"error": str(error)})
            self.respond(503, "application/json; charset=utf-8", body)
            return
        body = json.dumps({"query": query, "columns": columns, "rows": rows})
        self.respond(200, "application/json; charset=utf-8", body)


if __name__ == "__main__":
    print(f"Artist search available at http://{HOST}:{PORT}")
    print("Sign in as 'jojointel' with the password supplied at startup")
    HTTPServer((HOST, PORT), Handler).serve_forever()
