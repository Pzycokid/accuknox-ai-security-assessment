"""
Task 3 - CSV Data Import to a Database
--------------------------------------
Read user records (name, email, optional city) from a CSV file and insert them
into a SQLite database.

Behaviour:
    * validates every row (name required, email must look like an email)
    * normalises emails (trim + lowercase) so duplicates are caught
    * email is UNIQUE in the table -> re-running the import never duplicates users
    * all inserts run in ONE transaction (all-or-nothing)
    * parameterised SQL -> values like  Robert'); DROP TABLE users;--  are stored as plain text
    * prints a summary and writes rejected rows to <csv>.rejected.csv

Usage:
    python csv_to_sqlite.py                                  # uses data/users.csv
    python csv_to_sqlite.py --csv other.csv --db users.db
"""

import argparse
import csv
import logging
import re
import sqlite3
import sys
from dataclasses import dataclass, field
from pathlib import Path

HERE = Path(__file__).parent
DEFAULT_CSV = HERE / "data" / "users.csv"
DEFAULT_DB = HERE / "users.db"
REQUIRED_COLUMNS = {"name", "email"}

# Practical email check (not full RFC 5322): something@domain.tld, no spaces.
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")

log = logging.getLogger("csv_import")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    email      TEXT NOT NULL UNIQUE,
    city       TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


@dataclass
class ImportResult:
    inserted: int = 0
    duplicates: int = 0
    rejected: list[tuple[int, dict, str]] = field(default_factory=list)  # (line, row, reason)


def validate_row(row: dict) -> tuple[dict | None, str | None]:
    """Return (clean_row, None) if valid, else (None, reason)."""
    name = (row.get("name") or "").strip()
    email = (row.get("email") or "").strip().lower()
    city = (row.get("city") or "").strip() or None

    if not name:
        return None, "missing name"
    if len(name) > 200:
        return None, "name too long"
    if not EMAIL_RE.fullmatch(email):
        return None, f"invalid email {email!r}"
    return {"name": name, "email": email, "city": city}, None


def read_csv(path: Path):
    """Yield (line_number, row_dict). utf-8-sig strips the BOM Excel adds."""
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        headers = {h.strip().lower() for h in (reader.fieldnames or [])}
        missing = REQUIRED_COLUMNS - headers
        if missing:
            raise ValueError(f"CSV is missing required column(s): {', '.join(sorted(missing))}")
        for row in reader:
            # normalise header names (" Email " -> "email")
            yield reader.line_num, {(k or "").strip().lower(): v for k, v in row.items()}


def import_users(csv_path: Path, conn: sqlite3.Connection) -> ImportResult:
    result = ImportResult()
    conn.executescript(SCHEMA)

    with conn:                                   # single transaction
        for line_no, raw in read_csv(csv_path):
            clean, reason = validate_row(raw)
            if clean is None:
                result.rejected.append((line_no, raw, reason))
                continue
            cur = conn.execute(
                "INSERT OR IGNORE INTO users (name, email, city) VALUES (?, ?, ?)",
                (clean["name"], clean["email"], clean["city"]),
            )
            if cur.rowcount == 1:
                result.inserted += 1
            else:
                result.duplicates += 1           # email already in the table
    return result


def write_rejects(result: ImportResult, csv_path: Path) -> Path | None:
    if not result.rejected:
        return None
    out = csv_path.with_suffix(".rejected.csv")
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["line", "name", "email", "reason"])
        for line_no, row, reason in result.rejected:
            w.writerow([line_no, row.get("name"), row.get("email"), reason])
    return out


def show_table(conn: sqlite3.Connection) -> None:
    rows = conn.execute("SELECT id, name, email, city FROM users ORDER BY id").fetchall()
    print(f"\n{'ID':>3}  {'Name':<32}  {'Email':<30}  City")
    print("-" * 80)
    for r in rows:
        print(f"{r[0]:>3}  {r[1][:32]:<32}  {r[2][:30]:<30}  {r[3] or '-'}")
    print(f"\n{len(rows)} user(s) in the table.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Import users from CSV into SQLite.")
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    if not args.csv.is_file():
        log.error("CSV file not found: %s", args.csv)
        return 1

    try:
        with sqlite3.connect(args.db) as conn:
            result = import_users(args.csv, conn)
            show_table(conn)
    except (ValueError, csv.Error, sqlite3.Error) as exc:
        log.error("Import failed, nothing was written: %s", exc)
        return 1

    print(f"\nInserted: {result.inserted}   Duplicates skipped: {result.duplicates}   "
          f"Rejected: {len(result.rejected)}")
    for line_no, _, reason in result.rejected:
        print(f"  line {line_no}: {reason}")
    rej = write_rejects(result, args.csv)
    if rej:
        print(f"Rejected rows written to {rej}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
