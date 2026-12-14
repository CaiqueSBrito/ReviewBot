"""Offline deterministic / OpenRouter-assisted CLI."""
from __future__ import annotations

import argparse
import os
import sys

from .core import ai_review, deterministic_review, render_comment, _dedupe, MAX_DIFF_BYTES


def main() -> int:
    parser = argparse.ArgumentParser(description="Review a unified diff without executing it.")
    parser.add_argument("diff", help="Path to a unified diff, or - for stdin")
    parser.add_argument("--ai", action="store_true", help="Also request OpenRouter (requires OPENROUTER_API_KEY)")
    args = parser.parse_args()
    stream = sys.stdin.buffer if args.diff == "-" else open(args.diff, "rb")
    try:
        data = stream.read(MAX_DIFF_BYTES + 1)
    finally:
        if stream is not sys.stdin.buffer:
            stream.close()
    if len(data) > MAX_DIFF_BYTES:
        parser.error(f"diff exceeds {MAX_DIFF_BYTES} bytes")
    diff = data.decode("utf-8", errors="replace")
    findings = deterministic_review(diff)
    status = "not requested; deterministic checks only"
    if args.ai:
        token = os.getenv("OPENROUTER_API_KEY")
        if token:
            try:
                findings.extend(ai_review(diff, token))
                status = "completed via OpenRouter"
            except (OSError, TimeoutError, ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
                status = f"unavailable; deterministic checks only ({type(exc).__name__})"
        else:
            status = "unavailable (OPENROUTER_API_KEY not set); deterministic checks only"
    print(render_comment(_dedupe(findings), status))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
