# Spider-bot

`Main` generates `app.py` in the current directory. Keep Flask in a private
project virtualenv and the database in a private local directory:

```sh
python3 -m venv .venv
chmod 700 .venv
.venv/bin/python -m pip install -r requirements.txt
bash Main
.venv/bin/python app.py
```

The app binds only to `127.0.0.1:1080`. It stores `artists.db` in `.local-data`
(directory mode `0700`, file mode `0600`), ignored by Git. Existing rows are
preserved, and startup only adds missing columns.

The search defaults to men older than 55 in California with a VA rating of at
least 70%. The threshold and criteria are shown in the search form. Search is
read-only; adding or editing a row saves to the local database.