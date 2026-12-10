"""
Mock "student test scores" REST API (Flask).

The assignment does not name a scores API and there is no reliable public one,
so this small server stands in for it (see Assumptions in the README).

Endpoints:
    GET /api/students          -> list of students with their test scores
    GET /api/students/<id>     -> one student
    GET /health                -> {"status": "ok"}

Run:
    python mock_scores_api.py          # serves on http://127.0.0.1:5000
"""

import json
from pathlib import Path

from flask import Flask, abort, jsonify

DATA_FILE = Path(__file__).parent / "data" / "students.json"


def create_app(data_file: Path = DATA_FILE) -> Flask:
    app = Flask(__name__)
    students = json.loads(data_file.read_text(encoding="utf-8"))

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    @app.get("/api/students")
    def list_students():
        return jsonify(students)

    @app.get("/api/students/<int:student_id>")
    def get_student(student_id: int):
        for s in students:
            if s["id"] == student_id:
                return jsonify(s)
        abort(404)

    return app


if __name__ == "__main__":
    # Bind to localhost only and keep debug off - the debugger allows code execution.
    create_app().run(host="127.0.0.1", port=5000, debug=False)
