"""
Task 2 - Data Processing and Visualization
------------------------------------------
Fetch students' test scores from an API, calculate averages, and draw a bar chart.

What it computes:
    * each student's average across all subjects
    * the class (overall) average
    * the average per subject

Chart: one bar per student (their average), a dashed line for the class average,
bars coloured green / red for above / below the class average.

Usage:
    python mock_scores_api.py                     # terminal 1: start the API
    python scores_chart.py                        # terminal 2: fetch + chart
    python scores_chart.py --url http://host/api/students --out chart.png
"""

import argparse
import logging
import sys
from pathlib import Path
from statistics import mean

import matplotlib

matplotlib.use("Agg")                            # render to file, no GUI window needed
import matplotlib.pyplot as plt                  # noqa: E402
import requests                                  # noqa: E402

DEFAULT_URL = "http://127.0.0.1:5000/api/students"
DEFAULT_OUT = Path(__file__).parent / "output" / "student_scores.png"
TIMEOUT_SECONDS = 10

log = logging.getLogger("scores")


# ---------------------------------------------------------------- 1. FETCH
def fetch_students(url: str) -> list[dict]:
    resp = requests.get(url, timeout=TIMEOUT_SECONDS)
    resp.raise_for_status()
    data = resp.json()
    if not isinstance(data, list):
        raise ValueError("Expected a JSON list of students")
    return data


# ---------------------------------------------------------------- 2. VALIDATE
def validate(students: list[dict]) -> list[dict]:
    """Keep only well-formed records; scores must be numbers between 0 and 100."""
    clean = []
    for s in students:
        name = s.get("name")
        scores = s.get("scores")
        if not name or not isinstance(scores, dict) or not scores:
            log.warning("Skipping malformed record: %r", s)
            continue
        valid = {
            subj: float(v) for subj, v in scores.items()
            if isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 100
        }
        if len(valid) != len(scores):
            log.warning("Dropped invalid score(s) for %s", name)
        if valid:
            clean.append({"name": str(name), "scores": valid})
    return clean


# ---------------------------------------------------------------- 3. PROCESS
def compute_stats(students: list[dict]) -> dict:
    if not students:
        raise ValueError("No valid student records to process")

    per_student = {s["name"]: mean(s["scores"].values()) for s in students}

    subjects: dict[str, list[float]] = {}
    for s in students:
        for subj, score in s["scores"].items():
            subjects.setdefault(subj, []).append(score)
    per_subject = {subj: mean(vals) for subj, vals in subjects.items()}

    all_scores = [v for s in students for v in s["scores"].values()]
    return {
        "per_student": per_student,
        "per_subject": per_subject,
        "class_average": mean(all_scores),   # mean of every individual score
    }


# ---------------------------------------------------------------- 4. VISUALIZE
def plot(stats: dict, out_path: Path) -> Path:
    names = list(stats["per_student"])
    avgs = list(stats["per_student"].values())
    class_avg = stats["class_average"]
    colours = ["#2e7d32" if a >= class_avg else "#c62828" for a in avgs]

    fig, ax = plt.subplots(figsize=(11, 6))
    bars = ax.bar(names, avgs, color=colours)
    ax.bar_label(bars, fmt="%.1f", padding=3, fontsize=9,
                 bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none"))
    ax.axhline(class_avg, linestyle="--", color="#1f3b73", zorder=1,
               label=f"Class average = {class_avg:.1f}")

    ax.set_title("Average Test Score per Student")
    ax.set_xlabel("Student")
    ax.set_ylabel("Average score (out of 100)")
    ax.set_ylim(0, 105)
    ax.legend(loc="lower right")
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()

    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def print_report(stats: dict) -> None:
    print("\nAverage per student")
    for name, avg in sorted(stats["per_student"].items(), key=lambda kv: -kv[1]):
        print(f"  {name:<10} {avg:6.2f}")
    print("\nAverage per subject")
    for subj, avg in stats["per_subject"].items():
        print(f"  {subj:<10} {avg:6.2f}")
    print(f"\nClass average: {stats['class_average']:.2f}")


# ---------------------------------------------------------------- MAIN
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch student scores and chart them.")
    parser.add_argument("--url", default=DEFAULT_URL, help="scores API endpoint")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="PNG output path")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    try:
        students = validate(fetch_students(args.url))
        stats = compute_stats(students)
    except (requests.RequestException, ValueError) as exc:
        log.error("%s", exc)
        log.error("Is the API running?  python mock_scores_api.py")
        return 1

    print_report(stats)
    path = plot(stats, args.out)
    print(f"\nChart saved to {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
