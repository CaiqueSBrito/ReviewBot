"""Score ReviewBot on authored diffs through its production review functions.

python -m evaluation.run --call   request one AI review per case (paid) and save raw responses
python -m evaluation.run          replay the saved responses offline and check the published summary
python -m evaluation.run --write  replay offline and rewrite the summary
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import math
import os
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from evaluation.cases import build
from reviewbot.core import OPENROUTER_MODEL, Finding, _dedupe, ai_review, deterministic_review

HERE = Path(__file__).parent
RESPONSES = HERE / "responses.json"
ADJUDICATIONS = HERE / "adjudications.json"
SUMMARY = HERE / "summary.json"
COST_CAP_USD = 0.10


def call_model() -> None:
    if RESPONSES.exists():
        raise SystemExit(f"{RESPONSES} already exists. Move it away to start a new run.")
    token = os.environ["OPENROUTER_API_KEY"]
    original = urllib.request.urlopen
    run = {"model": OPENROUTER_MODEL, "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "responses": {}}
    spent = 0.0
    for case in build():
        if spent >= COST_CAP_USD:
            raise SystemExit("Cost cap reached")
        captured = {}

        def recording(request, timeout):
            with original(request, timeout=timeout) as response:
                captured["body"] = response.read()
            return io.BytesIO(captured["body"])

        row = {}
        try:
            with patch("urllib.request.urlopen", recording), contextlib.redirect_stdout(io.StringIO()):
                ai_review(case["diff"], token)
        except Exception as exc:  # Keep provider and parsing failures in the results.
            row["error"] = type(exc).__name__
        if "body" in captured:
            body = json.loads(captured["body"])
            row |= {key: body.get(key) for key in ("model", "provider", "choices", "usage")}
            spent += (body.get("usage") or {}).get("cost") or 0
        run["responses"][case["id"]] = row
        RESPONSES.write_text(json.dumps(run, indent=1) + "\n")
    print(f"Saved {len(run['responses'])} responses, reported cost ${spent:.6f}")


def replay(case: dict, row: dict) -> list[Finding]:
    """Parse a saved response with the production parser and filters."""
    if "choices" not in row:
        return []
    body = io.BytesIO(json.dumps(row).encode())
    with patch("urllib.request.urlopen", lambda *_, **__: body), contextlib.redirect_stdout(io.StringIO()):
        try:
            return ai_review(case["diff"], "offline")
        except Exception as exc:
            if row.get("error") != type(exc).__name__:
                raise
            return []


def wilson(hits: int, total: int) -> list[float] | None:
    if not total:
        return None
    z, rate = 1.96, hits / total
    center = rate + z * z / (2 * total)
    margin = z * math.sqrt(rate * (1 - rate) / total + z * z / (4 * total * total))
    return [round(max(0, (center + sign * margin) / (1 + z * z / total)), 3) for sign in (-1, 1)]


def score(cases: list[dict], findings: dict[str, list[Finding]], verdicts: dict[str, dict], cost: float) -> dict:
    defects = [case for case in cases if case["lines"]]
    clean = [case for case in cases if not case["lines"]]
    detected, located, correct, total = [], 0, 0, 0
    by_category = defaultdict(lambda: [0, 0])
    for case in cases:
        matching = []
        for finding in findings[case["id"]]:
            total += 1
            key = f"{case['id']}:{finding.source}:{finding.line}:{finding.title}"
            if verdicts[key]["describes_defect"]:
                if not case["lines"]:
                    raise ValueError(f"{key} matches a defect in a clean case")
                matching.append(finding)
        correct += len(matching)
        if case["lines"]:
            by_category[case["category"]][1] += 1
            by_category[case["category"]][0] += bool(matching)
        if matching:
            detected.append(case["id"])
            located += any(finding.line in case["lines"] for finding in matching)
    precision, recall = correct / total if total else 0.0, len(detected) / len(defects)
    flagged = sum(bool(findings[case["id"]]) for case in clean)
    return {
        "defects_found": len(detected), "defects": len(defects), "recall": round(recall, 3),
        "recall_95": wilson(len(detected), len(defects)), "found_on_labeled_line": located,
        "correct_findings": correct, "findings": total, "precision": round(precision, 3),
        "precision_95": wilson(correct, total),
        "f1": round(2 * precision * recall / (precision + recall), 3) if precision + recall else 0.0,
        "clean_flagged": flagged, "clean": len(clean), "clean_flagged_95": wilson(flagged, len(clean)),
        "cost_usd": round(cost, 8), "cost_per_defect_found_usd": round(cost / len(detected), 8) if detected and cost else None,
        "by_category": {name: f"{hits}/{size}" for name, (hits, size) in sorted(by_category.items())},
        "missed": [case["id"] for case in defects if case["id"] not in detected],
    }


def summarize() -> dict:
    cases = build()
    run = json.loads(RESPONSES.read_text())
    rows = run["responses"]
    if set(rows) != {case["id"] for case in cases}:
        raise ValueError("Saved responses do not match the cases")
    rules = {case["id"]: deterministic_review(case["diff"]) for case in cases}
    model = {case["id"]: replay(case, rows[case["id"]]) for case in cases}
    hybrid = {key: _dedupe(rules[key] + model[key]) for key in rules}
    verdicts = json.loads(ADJUDICATIONS.read_text())
    cost = sum((row.get("usage") or {}).get("cost") or 0 for row in rows.values())
    return {
        "model": run["model"], "started_at": run["started_at"],
        "errors": sum("error" in row for row in rows.values()),
        "rules": score(cases, rules, verdicts, 0), "model_only": score(cases, model, verdicts, cost),
        "hybrid": score(cases, hybrid, verdicts, cost),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--call", action="store_true")
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if args.call:
        return call_model()
    summary = summarize()
    if args.write:
        SUMMARY.write_text(json.dumps(summary, indent=2) + "\n")
    elif summary != json.loads(SUMMARY.read_text()):
        raise SystemExit("summary.json does not match the replayed responses")
    for mode in ("rules", "model_only", "hybrid"):
        row = summary[mode]
        print(f"{mode:10}  found {row['defects_found']}/{row['defects']}  precision {row['correct_findings']}/{row['findings']}  "
              f"clean flagged {row['clean_flagged']}/{row['clean']}")


if __name__ == "__main__":
    main()
