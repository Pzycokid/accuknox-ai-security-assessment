# AccuKnox: AI Security Engineer Trainee Assessment

**Candidate:** Likhith H S · [GitHub: Pzycokid](https://github.com/Pzycokid)

All answers to the three problem statements are in this repository.

| Problem | Question | Answer |
|---|---|---|
| **1.1** | API data retrieval and storage (books → SQLite → display) | [`task1_books_api/`](task1_books_api/) |
| **1.2** | Data processing and visualisation (scores API → average → bar chart) | [`task2_scores_chart/`](task2_scores_chart/) |
| **1.3** | CSV data import to a database | [`task3_csv_import/`](task3_csv_import/) |
| **1.4** | Most complex Python code I have written | **RedSim**: https://github.com/Pzycokid/redsim |
| **1.5** | Most complex database code I have written | **CloudTrace `store.py`**: https://github.com/Pzycokid/cloudtrace/blob/main/collector/store.py |
| **2.1** | Self-rating on LLM, DL, AI, ML | [`assignment2_ai_concepts/ANSWERS.md#q1-self-rating`](assignment2_ai_concepts/ANSWERS.md#q1-self-rating) |
| **2.2** | Architecture of an LLM chatbot | [`assignment2_ai_concepts/ANSWERS.md`](assignment2_ai_concepts/ANSWERS.md#q2-key-architectural-components-of-an-llm-based-chatbot) |
| **2.3** | Vector databases and choosing one | [`assignment2_ai_concepts/ANSWERS.md`](assignment2_ai_concepts/ANSWERS.md#q3-vector-databases) |
| **3** | Project I'm proud of + why it was hard | [`assignment3_project/ANSWER.md`](assignment3_project/ANSWER.md) |

---

## Quick start

Requires Python 3.10+.

```bash
git clone https://github.com/Pzycokid/accuknox-ai-security-assessment.git
cd accuknox-ai-security-assessment
pip install -r requirements.txt

# Task 1: fetch books from Open Library, store in SQLite, display from the DB
python task1_books_api/books_api_to_sqlite.py --query "cyber security" --limit 15

# Task 2: start the scores API, then fetch, average and chart
python task2_scores_chart/mock_scores_api.py          # terminal 1
python task2_scores_chart/scores_chart.py             # terminal 2 -> output/student_scores.png

# Task 3: import users.csv into SQLite
python task3_csv_import/csv_to_sqlite.py

# Tests (13 unit + end-to-end tests, no network needed)
python -m pytest -q
```

---

## Problem 1.1: API → SQLite → display

`task1_books_api/books_api_to_sqlite.py`

```
Open Library API ──► fetch (timeout, retries) ──► normalise/validate ──► SQLite UPSERT ──► SELECT ──► table
```

- **API:** [Open Library Search](https://openlibrary.org/dev/docs/api/search) returns title, `author_name[]` and `first_publish_year`. No API key needed.
- **Storage:** table `books(id, ol_key UNIQUE, title, author, publication_year, fetched_at)`. The insert is an **UPSERT** on the Open Library work key, so re-running updates rows instead of duplicating them.
- **Display** reads back **from the database**, not the API response, which proves the data was stored.
- **Robustness:** HTTP retries with back-off on 429/5xx, 15 s timeout, `raise_for_status()`, response shape validation, a `--from-file` offline mode (`sample_books.json`) for when the API is down.

Sample output:

```
 ID  Title                                          Author                          Year
----------------------------------------------------------------------------------------
 10  Cyber Security                                 Edward Amoroso                  2006
  2  Cyber Security                                 Nina Godpole, Sunit Belapure    2011
  9  Cyber security policy guidebook                Jennifer L. Bayuk               2012
  5  The NICE Cyber Security Framework              Izzat Alsmadi                   2019
...
12 book(s) stored in the database.
```

## Problem 1.2: API → average → bar chart

`task2_scores_chart/mock_scores_api.py` + `scores_chart.py`

- `mock_scores_api.py` is a small Flask REST API (`GET /api/students`, `GET /api/students/<id>`) serving 10 students × 3 subjects from `data/students.json`.
- `scores_chart.py` fetches the data, **validates** it (scores must be numeric and 0–100; bad records are logged and skipped), then calculates:
  - each student's average,
  - the average per subject,
  - the **class average** (mean of all individual scores).
- The bar chart shows one bar per student, a dashed class-average line, and green/red bars for above/below average.

![Student scores chart](task2_scores_chart/output/student_scores.png)

## Problem 1.3: CSV → SQLite

`task3_csv_import/csv_to_sqlite.py`

The sample `data/users.csv` is **deliberately messy** to show how real-world data is handled:

| Row in CSV | Result |
|---|---|
| `KABIR.SINGH@Example.com` then `kabir.singh@example.com` | Email normalised to lowercase; the second is a **duplicate** and is skipped (`email UNIQUE`) |
| `rohan.mehta@example`, `arjun reddy@example.com` | **Rejected**: invalid email |
| Empty name | **Rejected**: missing name |
| `  vikram.nair@example.com  ` | Whitespace trimmed, inserted |
| `Robert'); DROP TABLE users;--` | Stored **as plain text**. Parameterised queries make SQL injection impossible |

```
Inserted: 8   Duplicates skipped: 1   Rejected: 3
  line 6: invalid email 'rohan.mehta@example'
  line 7: missing name
  line 13: invalid email 'arjun reddy@example.com'
Rejected rows written to data/users.rejected.csv
```

Other details: required-column check, BOM-safe reading (`utf-8-sig`, for CSVs saved from Excel), the whole import runs in **one transaction** (all-or-nothing), and the import is idempotent (re-running inserts 0 new rows).

## Problems 1.4 and 1.5: links

- **1.4 Most complex Python: [RedSim](https://github.com/Pzycokid/redsim).** An ATT&CK adversary-simulation engine: 13 JSON scenarios, 9 technique modules, kill-chain augmentation, risk scoring, and JSON/PDF reporting, with CI running flake8 + Bandit + schema validation.
- **1.5 Most complex database code: [CloudTrace `collector/store.py`](https://github.com/Pzycokid/cloudtrace/blob/main/collector/store.py).** Tamper-evident evidence storage for a cloud-forensics lab. It keeps an append-only **SHA-256 hash-chained** JSONL log (any edited or deleted line breaks the chain, and `verify_chain()` pinpoints it), mirrored to a write-once folder, plus a thread-safe SQLite store of normalised events and detection alerts for the SOC dashboard.

---

## Assumptions

1. **Books API (1.1):** no API was specified, so I used the public Open Library Search API. "Author" is stored as a comma-joined string because a book can have several authors. A normalised `authors` + `book_authors` table would be the next step at scale. Missing years are stored as `NULL`.
2. **Scores API (1.2):** no reliable public student-scores API exists, so I wrote a small Flask API that serves a JSON dataset. `scores_chart.py` takes `--url`, so it works against any API returning the same shape: `[{"name": ..., "scores": {"subject": score}}]`.
3. **"Average score" (1.2):** I report three averages (per student, per subject, and class-wide). The chart plots per-student averages against the class average.
4. **CSV columns (1.3):** `name` and `email` are required; `city` is optional. Email is the unique identity of a user, compared case-insensitively. Email validation is a practical regex, not full RFC 5322.
5. **Database:** SQLite, as the task states. Database files are created next to each script and are git-ignored.
6. **Security choices:** the assessment is for a *security* role, so all three scripts use parameterised SQL, input validation, request timeouts and transactions. The Flask API binds to `127.0.0.1` with debug mode off.

## Repository layout

```
├── task1_books_api/        books_api_to_sqlite.py, sample_books.json
├── task2_scores_chart/     mock_scores_api.py, scores_chart.py, data/, output/
├── task3_csv_import/       csv_to_sqlite.py, data/users.csv
├── tests/                  test_tasks.py (13 tests)
├── assignment2_ai_concepts/ANSWERS.md
├── assignment3_project/ANSWER.md
└── requirements.txt
```
