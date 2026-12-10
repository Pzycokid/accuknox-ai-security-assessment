"""
Task 1 - API Data Retrieval and Storage
---------------------------------------
Fetch a list of books (title, author, publication year) from a public REST API,
store them in a local SQLite database, then read them back from the database
and display them.

API used: Open Library Search API (free, no key needed)
    https://openlibrary.org/search.json?q=<query>&fields=key,title,author_name,first_publish_year

Usage:
    python books_api_to_sqlite.py                      # default query "cyber security"
    python books_api_to_sqlite.py --query "python" --limit 15
    python books_api_to_sqlite.py --from-file sample_books.json   # offline mode
"""

import argparse
import json
import logging
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

API_URL = "https://openlibrary.org/search.json"
DEFAULT_DB = Path(__file__).with_name("books.db")
TIMEOUT_SECONDS = 15

log = logging.getLogger("books")


# ---------------------------------------------------------------- 1. FETCH
def make_session() -> requests.Session:
    """HTTP session that retries on network errors / 429 / 5xx with backoff."""
    retry = Retry(total=3, backoff_factor=1,
                  status_forcelist=(429, 500, 502, 503, 504),
                  allowed_methods=("GET",))
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers["User-Agent"] = "books-assessment-script/1.0"
    return session


def fetch_books(query: str, limit: int) -> list[dict]:
    """Call the API and return the raw list of book documents."""
    params = {
        "q": query,
        "limit": limit,
        "fields": "key,title,author_name,first_publish_year",
    }
    resp = make_session().get(API_URL, params=params, timeout=TIMEOUT_SECONDS)
    resp.raise_for_status()                       # fail loudly on 4xx/5xx
    payload = resp.json()
    docs = payload.get("docs")
    if not isinstance(docs, list):
        raise ValueError("Unexpected API response: 'docs' list missing")
    return docs


# ---------------------------------------------------------------- 2. CLEAN
def normalize(doc: dict) -> dict | None:
    """Map one API document to our table's columns. Returns None if unusable."""
    key = doc.get("key")
    title = (doc.get("title") or "").strip()
    if not key or not title:
        return None                               # skip records with no id/title

    authors = doc.get("author_name") or []
    year = doc.get("first_publish_year")
    return {
        "ol_key": str(key),
        "title": title[:500],                     # cap length - never trust input size
        "author": ", ".join(a.strip() for a in authors if a) or "Unknown",
        "publication_year": year if isinstance(year, int) else None,
    }


# ---------------------------------------------------------------- 3. STORE
SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id               INTEGER PRIMARY KEY,
    ol_key           TEXT    NOT NULL UNIQUE,   -- Open Library work id, used to avoid duplicates
    title            TEXT    NOT NULL,
    author           TEXT    NOT NULL,
    publication_year INTEGER,
    fetched_at       TEXT    NOT NULL
);
"""

UPSERT = """
INSERT INTO books (ol_key, title, author, publication_year, fetched_at)
VALUES (:ol_key, :title, :author, :publication_year, :fetched_at)
ON CONFLICT(ol_key) DO UPDATE SET
    title = excluded.title,
    author = excluded.author,
    publication_year = excluded.publication_year,
    fetched_at = excluded.fetched_at;
"""


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)


def save_books(conn: sqlite3.Connection, books: list[dict]) -> int:
    """Insert or update books in one transaction. Parameterised SQL = no SQL injection."""
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    rows = [{**b, "fetched_at": now} for b in books]
    with conn:                                    # commit on success, rollback on error
        conn.executemany(UPSERT, rows)
    return len(rows)


# ---------------------------------------------------------------- 4. DISPLAY
def load_books(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    conn.row_factory = sqlite3.Row
    return conn.execute(
        "SELECT id, title, author, publication_year FROM books "
        "ORDER BY publication_year IS NULL, publication_year, title"
    ).fetchall()


def display(rows: list[sqlite3.Row]) -> None:
    if not rows:
        print("No books in the database.")
        return

    def cut(text, width):
        text = str(text)
        return text if len(text) <= width else text[: width - 3] + "..."

    header = f"{'ID':>3}  {'Title':<45}  {'Author':<30}  {'Year':>4}"
    print(header)
    print("-" * len(header))
    for r in rows:
        year = r["publication_year"] if r["publication_year"] is not None else "-"
        print(f"{r['id']:>3}  {cut(r['title'], 45):<45}  {cut(r['author'], 30):<30}  {year:>4}")
    print(f"\n{len(rows)} book(s) stored in the database.")


# ---------------------------------------------------------------- MAIN
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch books from an API into SQLite.")
    parser.add_argument("--query", default="cyber security", help="search term")
    parser.add_argument("--limit", type=int, default=20, help="number of books (1-100)")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="SQLite file path")
    parser.add_argument("--from-file", type=Path, help="read API JSON from a file (offline)")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    if not 1 <= args.limit <= 100:
        parser.error("--limit must be between 1 and 100")

    try:
        if args.from_file:
            docs = json.loads(args.from_file.read_text(encoding="utf-8"))["docs"]
        else:
            log.info("Fetching books for %r from Open Library ...", args.query)
            docs = fetch_books(args.query, args.limit)
    except (requests.RequestException, ValueError, KeyError, OSError) as exc:
        log.error("Could not get book data: %s", exc)
        return 1

    books = [b for b in (normalize(d) for d in docs) if b]
    log.info("API returned %d records, %d valid", len(docs), len(books))

    with sqlite3.connect(args.db) as conn:
        init_db(conn)
        saved = save_books(conn, books)
        log.info("Saved %d book(s) to %s", saved, args.db)
        display(load_books(conn))                 # display comes FROM the DB, not the API
    return 0


if __name__ == "__main__":
    sys.exit(main())
