"""Unit tests for all three Problem-1 tasks. Run:  python -m pytest -q"""

import json
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for sub in ("task1_books_api", "task2_scores_chart", "task3_csv_import"):
    sys.path.insert(0, str(ROOT / sub))

import books_api_to_sqlite as books        # noqa: E402
import csv_to_sqlite as csvimp             # noqa: E402
import mock_scores_api                      # noqa: E402
import scores_chart as scores              # noqa: E402


# ------------------------------------------------------------------ Task 1
def test_normalize_book_handles_missing_fields():
    assert books.normalize({"title": "No key"}) is None
    b = books.normalize({"key": "/works/X", "title": " T ", "author_name": ["A", "B"],
                         "first_publish_year": 2001})
    assert b == {"ol_key": "/works/X", "title": "T", "author": "A, B", "publication_year": 2001}
    b = books.normalize({"key": "/works/Y", "title": "T", "first_publish_year": "abc"})
    assert b["author"] == "Unknown" and b["publication_year"] is None


def test_books_saved_and_upsert_does_not_duplicate():
    conn = sqlite3.connect(":memory:")
    books.init_db(conn)
    rec = {"ol_key": "/works/1", "title": "Old", "author": "A", "publication_year": 2000}
    books.save_books(conn, [rec])
    books.save_books(conn, [{**rec, "title": "New"}])          # same key -> update
    rows = books.load_books(conn)
    assert len(rows) == 1 and rows[0]["title"] == "New"


def test_books_offline_end_to_end(tmp_path):
    sample = ROOT / "task1_books_api" / "sample_books.json"
    db = tmp_path / "b.db"
    assert books.main(["--from-file", str(sample), "--db", str(db)]) == 0
    count = sqlite3.connect(db).execute("SELECT COUNT(*) FROM books").fetchone()[0]
    assert count == len(json.loads(sample.read_text(encoding="utf-8"))["docs"])


# ------------------------------------------------------------------ Task 2
def test_validate_drops_bad_scores():
    data = [{"name": "A", "scores": {"m": 50, "s": 150, "e": "x", "b": True}},
            {"name": "", "scores": {"m": 10}},
            {"name": "B", "scores": {"m": 100}}]
    clean = scores.validate(data)
    assert clean == [{"name": "A", "scores": {"m": 50.0}}, {"name": "B", "scores": {"m": 100.0}}]


def test_compute_stats():
    stats = scores.compute_stats([{"name": "A", "scores": {"m": 80, "s": 60}},
                                  {"name": "B", "scores": {"m": 100, "s": 100}}])
    assert stats["per_student"] == {"A": 70, "B": 100}
    assert stats["per_subject"] == {"m": 90, "s": 80}
    assert stats["class_average"] == 85


def test_compute_stats_empty_raises():
    with pytest.raises(ValueError):
        scores.compute_stats([])


def test_mock_api_and_chart(tmp_path, monkeypatch):
    client = mock_scores_api.create_app().test_client()
    assert client.get("/api/students/999").status_code == 404
    students = client.get("/api/students").get_json()
    assert len(students) == 10

    monkeypatch.setattr(scores, "fetch_students", lambda url: students)
    out = tmp_path / "chart.png"
    assert scores.main(["--out", str(out)]) == 0
    assert out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


# ------------------------------------------------------------------ Task 3
@pytest.mark.parametrize("row,ok", [
    ({"name": "A", "email": " A@B.COM "}, True),
    ({"name": "", "email": "a@b.com"}, False),
    ({"name": "A", "email": "a@b"}, False),
    ({"name": "A", "email": "a b@c.com"}, False),
])
def test_validate_row(row, ok):
    clean, reason = csvimp.validate_row(row)
    assert (clean is not None) == ok
    if ok:
        assert clean["email"] == "a@b.com"


def test_csv_import_sample(tmp_path):
    conn = sqlite3.connect(tmp_path / "u.db")
    result = csvimp.import_users(ROOT / "task3_csv_import" / "data" / "users.csv", conn)
    assert result.inserted == 8
    assert result.duplicates == 1           # Kabir's email appears twice (different case)
    assert len(result.rejected) == 3        # bad email x2, missing name x1
    # SQL-injection-looking name is stored as text and the table still exists
    name = conn.execute("SELECT name FROM users WHERE email='bobby.tables@example.com'").fetchone()[0]
    assert name.startswith("Robert');")

    again = csvimp.import_users(ROOT / "task3_csv_import" / "data" / "users.csv", conn)
    assert again.inserted == 0 and again.duplicates == 9   # idempotent re-run


def test_csv_missing_column_rolls_back(tmp_path):
    bad = tmp_path / "bad.csv"
    bad.write_text("name,phone\nA,123\n", encoding="utf-8")
    conn = sqlite3.connect(tmp_path / "u.db")
    with pytest.raises(ValueError, match="email"):
        csvimp.import_users(bad, conn)
