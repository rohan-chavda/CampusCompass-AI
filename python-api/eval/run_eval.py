"""Measure routing accuracy on a labelled set of realistic student questions.

Usage (from python-api/):  python eval/run_eval.py
Also runs in Google Colab (see notebooks/CampusCompass_Colab.ipynb).
"""
from __future__ import annotations

import csv
import os
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
os.environ.setdefault("CAMPUSCOMPASS_ENABLE_AI", "false")  # measure retrieval only, no API cost

from campuscompass.engine import answer  # noqa: E402


def load(path: Path = HERE / "gold_questions.csv") -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def evaluate(rows: list[dict] | None = None) -> dict:
    rows = rows or load()
    results = []
    for row in rows:
        got = answer(row["question"])
        results.append({**row, "got": got.get("topicId"), "intent": got["intent"]})
    correct = sum(r["got"] == r["expected"] for r in results)
    return {
        "total": len(results),
        "accuracy": correct / len(results),
        "fallback_rate": sum(r["intent"] == "fallback" for r in results) / len(results),
        "errors": [r for r in results if r["got"] != r["expected"]],
        "by_intent": Counter(r["intent"] for r in results),
    }


if __name__ == "__main__":
    report = evaluate()
    print(f"Questions: {report['total']}")
    print(f"Routing accuracy: {report['accuracy']:.1%}")
    print(f"Fallback rate: {report['fallback_rate']:.1%}")
    for err in report["errors"]:
        print(f"  MISS  {err['question']!r}: expected {err['expected']}, got {err['got']}")
