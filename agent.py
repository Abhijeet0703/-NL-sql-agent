from __future__ import annotations

"""
NL-SQL Agent – the core orchestrator.

Pipeline (every run):
  1. Retrieve database schema  (tool: get_schema)
  2. Generate SQL from question + schema  (tool: generate_sql, via Gemini)
  3. Execute SQL against the database  (tool: execute_query)
     → on failure, ask Gemini to fix the SQL and retry (up to MAX_RETRIES)
  4. Generate a natural-language answer from the results  (tool: generate_answer)
  5. Log every step with inputs, outputs, tokens, and timing

Outcome statement:
  "Given a natural language question about a database, return the correct
   answer along with the SQL query that produced it."
"""

import time

from config import MAX_RETRIES
from llm import GeminiLLM
from logger import AgentLogger
from tools import SQLTools


class NLSQLAgent:
    """Answers natural-language questions about a SQLite database."""

    def __init__(
        self,
        db_path: str,
        api_key: str,
        model_name: str = "gemini-3.5-flash-lite",
        log_dir: str = "logs",
    ):
        self.tools = SQLTools(db_path)
        self.llm = GeminiLLM(api_key, model_name)
        self.logger = AgentLogger(log_dir)

    def run(self, question: str) -> dict:
        """Run the full pipeline for *question* and return the result dict."""
        run_id = self.logger.start_run(question)

        try:
            return self._pipeline(question)
        except Exception as exc:
            output = {"answer": f"Agent error: {exc}", "sql": None, "result": None}
            self.logger.end_run(output, status="error", error=str(exc))
            return {**output, "run_id": run_id}

    # ------------------------------------------------------------------

    def _pipeline(self, question: str) -> dict:
        # ── Step 1: Retrieve schema ──────────────────────────────────
        t0 = time.perf_counter()
        schema = self.tools.get_schema()
        schema_ms = (time.perf_counter() - t0) * 1000

        self.logger.log_tool_call(
            tool_name="get_schema",
            tool_input={"db_path": self.tools.db_path},
            tool_output={
                "tables": list(schema.keys()),
                "table_count": len(schema),
            },
            duration_ms=schema_ms,
        )

        # ── Step 2: Generate SQL ─────────────────────────────────────
        gen = self.llm.generate_sql(question, schema)
        sql = gen["sql"]

        self.logger.log_tool_call(
            tool_name="generate_sql",
            tool_input={
                "question": question,
                "schema_tables": list(schema.keys()),
                "tables_sent": gen.get("tables_sent", list(schema.keys())),
            },
            tool_output={"sql": sql},
            duration_ms=gen["duration_ms"],
            tokens=gen["tokens"],
        )

        # ── Step 3: Execute (with retry) ─────────────────────────────
        exec_result = None
        for attempt in range(1, MAX_RETRIES + 1):
            t0 = time.perf_counter()
            exec_result = self.tools.execute_query(sql)
            exec_ms = (time.perf_counter() - t0) * 1000

            self.logger.log_tool_call(
                tool_name="execute_query",
                tool_input={"sql": sql, "attempt": attempt},
                tool_output={
                    "success": exec_result["success"],
                    "row_count": exec_result["row_count"],
                    "error": exec_result["error"],
                    "columns": exec_result["columns"],
                    "rows_preview": exec_result["rows"][:5],
                },
                duration_ms=exec_ms,
            )

            if exec_result["success"]:
                break

            # Ask the LLM to fix the query
            if attempt < MAX_RETRIES:
                fix = self.llm.fix_sql(
                    question, schema, sql, exec_result["error"]
                )
                old_sql = sql
                sql = fix["sql"]

                self.logger.log_tool_call(
                    tool_name="fix_sql",
                    tool_input={
                        "question": question,
                        "failed_sql": old_sql,
                        "error": exec_result["error"],
                        "attempt": attempt,
                    },
                    tool_output={"fixed_sql": sql},
                    duration_ms=fix["duration_ms"],
                    tokens=fix["tokens"],
                )

        # All retries exhausted
        if not exec_result["success"]:
            output = {
                "answer": (
                    f"Failed after {MAX_RETRIES} attempts. "
                    f"Last error: {exec_result['error']}"
                ),
                "sql": sql,
                "result": None,
            }
            log = self.logger.end_run(
                output, status="error", error=exec_result["error"]
            )
            return {**output, "run_id": log["run_id"]}

        # ── Step 4: Generate natural-language answer ──────────────────
        ans = self.llm.generate_answer(question, sql, exec_result)

        self.logger.log_tool_call(
            tool_name="generate_answer",
            tool_input={
                "question": question,
                "sql": sql,
                "row_count": exec_result["row_count"],
            },
            tool_output={"answer": ans["answer"]},
            duration_ms=ans["duration_ms"],
            tokens=ans["tokens"],
        )

        output = {
            "answer": ans["answer"],
            "sql": sql,
            "result": {
                "columns": exec_result["columns"],
                "rows": exec_result["rows"],
                "row_count": exec_result["row_count"],
            },
        }
        log = self.logger.end_run(output, status="success")

        return {
            **output,
            "run_id": log["run_id"],
            "duration_ms": log["total_duration_ms"],
            "tokens": log["total_tokens"],
        }
