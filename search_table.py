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
  <label>Age<input id="age" type="number" min="0" value="55"></label>
  <label>State<input id="state" value="CA" maxlength="2"></label>
  <label>VA benefit<select id="va">
    <option value="">Any</option><option value="yes" selected>Yes</option>
    <option value="no">No</option>
  </select></label>
  <button>Search</button>
  <button type="button" onclick="clearSearch()">Clear</button>
</form>
<p>California includes CA; VA benefit is set to Yes.</p>
<p id="status" aria-live="polite"></p>
<div><table id="results"></table></div>
<script>
const $=id=>document.getElementById(id);
async function search(){
  const params=new URLSearchParams({q:$('query').value.trim(),age:$('age').value,
    state:$('state').value.trim(),va:$('va').value});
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


def search_rows(query, age, state, va):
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
        if age:
            requested.add("age")
        if state:
            requested.add("state")
        if va:
            requested.add("va_benefit")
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

    if age:
        if not age.isdigit():
            raise SearchFilterError("Age must be a whole number")
        rows = [row for row in rows if number(row.get("age")) == int(age)]

    state = state.strip().casefold()
    if state:
        aliases = {"ca": {"ca", "california"}, "california": {"ca", "california"}}
        wanted = aliases.get(state, {state})
        rows = [row for row in rows
                if str(row.get("state") or "").strip().casefold() in wanted]

    va = va.strip().casefold()
    if va:
        if va == "yes":
            accepted = {"yes", "true", "1", "y"}
        elif va == "no":
            accepted = {"no", "false", "0", "n"}
        else:
            raise SearchFilterError("VA benefit must be yes or no")
        rows = [row for row in rows
                if str(row.get("va_benefit") or "").strip().casefold() in accepted]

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
        age = params.get("age", [""])[0].strip()
        state = params.get("state", [""])[0].strip()
        va = params.get("va", [""])[0].strip()
        try:
            columns, rows = search_rows(query, age, state, va)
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
