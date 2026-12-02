#!/usr/bin/env python3
"""
Batch runner – execute every question in inputs.json and collect results.

Usage:
    python batch_run.py               # run all 24 inputs
    python batch_run.py --ids 1 5 12  # run specific IDs only

After the run, check:
  - logs/  for per-run JSON logs
  - logs/<date>_combined.jsonl for the full batch in one file
  - stdout for a summary table
"""

import argparse
import json
import sys
import time
import warnings

warnings.filterwarnings("ignore")  # suppress noisy library warnings

from tabulate import tabulate

from agent import NLSQLAgent
from config import DB_PATH, GEMINI_API_KEY, LOG_DIR, MODEL_NAME, validate


def main():
    validate()

    parser = argparse.ArgumentParser(description="Batch-run NL-SQL agent.")
    parser.add_argument(
        "--ids", type=int, nargs="*", help="Run only these question IDs."
    )
    args = parser.parse_args()

    with open("inputs.json") as f:
        inputs = json.load(f)

    if args.ids:
        inputs = [q for q in inputs if q["id"] in args.ids]

    if not inputs:
        print("No matching questions found.")
        sys.exit(1)

    agent = NLSQLAgent(
        db_path=DB_PATH,
        api_key=GEMINI_API_KEY,
        model_name=MODEL_NAME,
        log_dir=LOG_DIR,
    )

    summary_rows = []
    total_tokens = 0
    total_time = 0
    success_count = 0

    print(f"Running {len(inputs)} questions...\n")

    for entry in inputs:
        qid = entry["id"]
        question = entry["question"]
        difficulty = entry.get("difficulty", "?")

        print(f"[{qid:>2}] {question}")

        t0 = time.perf_counter()
        result = agent.run(question)
        wall_ms = (time.perf_counter() - t0) * 1000

        status = "✓" if result.get("result") else "✗"
        tokens = result.get("tokens", {}).get("total", 0)
        dur = result.get("duration_ms", wall_ms)

        if result.get("result"):
            success_count += 1

        total_tokens += tokens
        total_time += dur

        summary_rows.append(
            [qid, difficulty, status, tokens, f"{dur:.0f}", result.get("sql", "—")[:60]]
        )

        # Brief pause to respect API rate limits
        time.sleep(5)

    # ── Summary ──────────────────────────────────────────────────────

    print("\n" + "═" * 70)
    print("BATCH SUMMARY")
    print("═" * 70)

    headers = ["ID", "Diff", "OK?", "Tokens", "ms", "SQL (truncated)"]
    print(tabulate(summary_rows, headers=headers, tablefmt="rounded_grid"))

    print(
        f"\nResults: {success_count}/{len(inputs)} succeeded  |  "
        f"Total tokens: {total_tokens}  |  Total time: {total_time/1000:.1f}s"
    )
    print(f"Logs written to: {LOG_DIR}/")


if __name__ == "__main__":
    main()
