#!/usr/bin/env python3
"""
CLI – run a single natural-language question against the database.

Usage:
    python run.py "How many customers are there?"
    python run.py                          # interactive prompt
"""

import sys
import warnings

warnings.filterwarnings("ignore")  # suppress noisy library warnings

from tabulate import tabulate

from agent import NLSQLAgent
from config import DB_PATH, GEMINI_API_KEY, LOG_DIR, MODEL_NAME, validate


def main():
    validate()

    # Get the question
    if len(sys.argv) > 1:
        question = " ".join(sys.argv[1:])
    else:
        question = input("Question: ").strip()
        if not question:
            print("No question provided.")
            sys.exit(1)

    agent = NLSQLAgent(
        db_path=DB_PATH,
        api_key=GEMINI_API_KEY,
        model_name=MODEL_NAME,
        log_dir=LOG_DIR,
    )

    print(f"\n🔍 Question: {question}")
    print("─" * 60)

    result = agent.run(question)

    # -- Display --
    print(f"\n📝 SQL:\n   {result['sql']}\n")

    if result.get("result") and result["result"]["rows"]:
        rows = result["result"]["rows"][:15]
        cols = result["result"]["columns"]
        print(tabulate(rows, headers=cols, tablefmt="rounded_grid"))
        total = result["result"]["row_count"]
        if total > 15:
            print(f"   ... ({total} rows total, showing first 15)\n")
        else:
            print()

    print(f"💬 Answer:\n   {result['answer']}\n")

    if result.get("tokens"):
        t = result["tokens"]
        print(
            f"📊 Tokens: {t['prompt']} prompt + {t['completion']} completion "
            f"= {t['total']} total"
        )
    if result.get("duration_ms"):
        print(f"⏱  Time:   {result['duration_ms']:.0f} ms")
    if result.get("run_id"):
        print(f"📋 Log:    logs/*_{result['run_id']}.json")


if __name__ == "__main__":
    main()
