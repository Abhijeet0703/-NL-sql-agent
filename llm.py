from __future__ import annotations

"""
Gemini LLM wrapper for the NL-SQL Agent.

Three capabilities:
  generate_sql     – turn a question + schema into a SQL query
  fix_sql          – repair a query that failed execution
  generate_answer  – produce a natural-language answer from query results

Each method returns a dict with the result, token usage, and wall-clock time.
Uses the google-genai SDK (the current, supported Gemini Python client).
"""

import time
from google import genai


class GeminiLLM:
    """Thin wrapper around the Gemini API focused on SQL generation."""

    def __init__(self, api_key: str, model_name: str = "gemini-3.5-flash-lite"):
        self.client = genai.Client(api_key=api_key)
        self.model_name = model_name

    # ------------------------------------------------------------------
    # generate_sql
    # ------------------------------------------------------------------

    def generate_sql(self, question: str, schema: dict) -> dict:
        """Generate a SQL query from *question* and *schema*.

        Returns {"sql": str, "tokens": dict, "duration_ms": float}.
        """
        schema_text = self._format_schema(schema)
        prompt = (
            "You are a SQL expert. Given the database schema below and a "
            "natural language question, generate a valid SQLite SQL query "
            "that answers the question.\n\n"
            f"DATABASE SCHEMA:\n{schema_text}\n\n"
            "RULES:\n"
            "- Output ONLY the raw SQL query. No markdown, no explanation.\n"
            "- Use SQLite syntax.\n"
            "- Use JOINs when multiple tables are needed.\n"
            "- Use aliases for readability.\n"
            "- Handle NULL values appropriately.\n"
            "- Dates are stored as 'YYYY-MM-DD' strings.\n"
            "- For 'this year' or 'current year', use 2026.\n\n"
            f"QUESTION: {question}\n\n"
            "SQL:"
        )

        text, tokens, duration = self._call(prompt)
        sql = self._clean_sql(text)
        return {"sql": sql, "tokens": tokens, "duration_ms": duration}

    # ------------------------------------------------------------------
    # fix_sql
    # ------------------------------------------------------------------

    def fix_sql(
        self,
        question: str,
        schema: dict,
        failed_sql: str,
        error: str,
    ) -> dict:
        """Given a *failed_sql* and its *error*, generate a corrected query."""
        schema_text = self._format_schema(schema)
        prompt = (
            "You are a SQL expert. A SQL query failed with an error. "
            "Fix it.\n\n"
            f"DATABASE SCHEMA:\n{schema_text}\n\n"
            f"ORIGINAL QUESTION: {question}\n\n"
            f"FAILED SQL:\n{failed_sql}\n\n"
            f"ERROR:\n{error}\n\n"
            "RULES:\n"
            "- Output ONLY the corrected SQL query. No markdown, "
            "no explanation.\n"
            "- Use SQLite syntax.\n"
            "- Fix the specific error while still answering the original "
            "question.\n\n"
            "CORRECTED SQL:"
        )

        text, tokens, duration = self._call(prompt)
        sql = self._clean_sql(text)
        return {"sql": sql, "tokens": tokens, "duration_ms": duration}

    # ------------------------------------------------------------------
    # generate_answer
    # ------------------------------------------------------------------

    def generate_answer(
        self, question: str, sql: str, result: dict
    ) -> dict:
        """Produce a natural-language answer from the query result."""
        # Limit rows sent to the LLM to keep context small
        rows_preview = result["rows"][:20]
        prompt = (
            "Given the following question, SQL query, and query result, "
            "provide a clear natural language answer.\n\n"
            f"QUESTION: {question}\n\n"
            f"SQL QUERY:\n{sql}\n\n"
            f"RESULT (columns: {result['columns']}):\n{rows_preview}\n"
            f"Total rows returned: {result['row_count']}\n\n"
            "Provide a concise, direct answer. If the result is empty, "
            "say so clearly.\n\n"
            "Answer:"
        )

        text, tokens, duration = self._call(prompt)
        return {"answer": text.strip(), "tokens": tokens, "duration_ms": duration}

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _call(self, prompt: str) -> tuple[str, dict, float]:
        """Make a single Gemini API call with automatic retry on rate limits.

        Returns (text, token_dict, duration_ms).
        """
        max_attempts = 5
        for attempt in range(1, max_attempts + 1):
            try:
                start = time.perf_counter()
                response = self.client.models.generate_content(
                    model=self.model_name,
                    contents=prompt,
                )
                duration = (time.perf_counter() - start) * 1000
                tokens = self._extract_tokens(response)
                return response.text, tokens, round(duration, 2)
            except Exception as exc:
                if "429" in str(exc) and attempt < max_attempts:
                    wait = 2 ** attempt  # 2, 4, 8, 16s
                    time.sleep(wait)
                    continue
                raise

    @staticmethod
    def _clean_sql(raw: str) -> str:
        """Strip markdown code fences that the model sometimes adds."""
        sql = raw.strip()
        for prefix in ("```sql", "```SQL", "```"):
            if sql.startswith(prefix):
                sql = sql[len(prefix):]
        if sql.endswith("```"):
            sql = sql[:-3]
        return sql.strip()

    @staticmethod
    def _extract_tokens(response) -> dict:
        """Pull token counts from the Gemini response metadata."""
        try:
            u = response.usage_metadata
            return {
                "prompt": u.prompt_token_count,
                "completion": u.candidates_token_count,
                "total": u.total_token_count,
            }
        except Exception:
            return {"prompt": 0, "completion": 0, "total": 0}

    @staticmethod
    def _format_schema(schema: dict) -> str:
        """Render the schema dict as a compact text block for the prompt."""
        lines: list[str] = []
        for table, info in schema.items():
            cols = ", ".join(
                f"{c['name']} ({c['type']}{'  PK' if c['primary_key'] else ''})"
                for c in info["columns"]
            )
            lines.append(f"TABLE {table}: {cols}")

            for fk in info["foreign_keys"]:
                lines.append(
                    f"  FK: {table}.{fk['column']} -> "
                    f"{fk['references_table']}.{fk['references_column']}"
                )

            if info["sample_rows"]["rows"]:
                col_names = info["sample_rows"]["columns"]
                lines.append(f"  Sample rows ({info['row_count']} total):")
                for row in info["sample_rows"]["rows"]:
                    pairs = ", ".join(
                        f"{c}={v}" for c, v in zip(col_names, row)
                    )
                    lines.append(f"    {pairs}")
            lines.append("")
        return "\n".join(lines)
