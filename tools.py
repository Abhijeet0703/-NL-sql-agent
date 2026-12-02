from __future__ import annotations

"""
Database tools for the NL-SQL Agent.

Two tools:
  get_schema  – retrieves table names, columns, types, foreign keys, and
                sample rows so the LLM knows what it can query.
  execute_query – runs a SQL statement and returns the result or error.

Both are thin wrappers around sqlite3 with no LLM dependency.
"""

import sqlite3


class SQLTools:
    """Read-only tools for introspecting and querying a SQLite database."""

    def __init__(self, db_path: str):
        self.db_path = db_path
        self._schema_cache: dict | None = None

    # ------------------------------------------------------------------
    # Tool: get_schema
    # ------------------------------------------------------------------

    def get_schema(self) -> dict:
        """
        Return the full database schema as a dict keyed by table name.

        Each entry contains:
          columns        – list of {name, type, nullable, primary_key}
          foreign_keys   – list of {column, references_table, references_column}
          row_count       – total rows in the table
          sample_rows     – {columns: [...], rows: [[...]]}  (up to 3 rows)
        """
        if self._schema_cache is not None:
            return self._schema_cache

        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()

        cur.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        )
        tables = [r[0] for r in cur.fetchall()]

        schema: dict = {}
        for table in tables:
            # Columns
            cur.execute(f"PRAGMA table_info([{table}])")
            columns = [
                {
                    "name": row[1],
                    "type": row[2],
                    "nullable": not row[3],
                    "primary_key": bool(row[5]),
                }
                for row in cur.fetchall()
            ]

            # Foreign keys
            cur.execute(f"PRAGMA foreign_key_list([{table}])")
            foreign_keys = [
                {
                    "column": row[3],
                    "references_table": row[2],
                    "references_column": row[4],
                }
                for row in cur.fetchall()
            ]

            # Row count
            cur.execute(f"SELECT COUNT(*) FROM [{table}]")
            row_count = cur.fetchone()[0]

            # Sample rows
            cur.execute(f"SELECT * FROM [{table}] LIMIT 3")
            sample_rows = cur.fetchall()
            col_names = (
                [desc[0] for desc in cur.description] if cur.description else []
            )

            schema[table] = {
                "columns": columns,
                "foreign_keys": foreign_keys,
                "row_count": row_count,
                "sample_rows": {
                    "columns": col_names,
                    "rows": [list(r) for r in sample_rows],
                },
            }

        conn.close()
        self._schema_cache = schema
        return schema

    # ------------------------------------------------------------------
    # Tool: execute_query
    # ------------------------------------------------------------------

    def execute_query(self, sql: str) -> dict:
        """
        Execute *sql* against the database and return a result dict:

          success   – bool
          columns   – list of column names
          rows      – list of row lists
          row_count – number of rows returned
          error     – error message string or None
        """
        try:
            conn = sqlite3.connect(self.db_path)
            cur = conn.cursor()
            cur.execute(sql)

            rows = cur.fetchall()
            columns = (
                [desc[0] for desc in cur.description] if cur.description else []
            )
            conn.close()

            return {
                "success": True,
                "columns": columns,
                "rows": [list(r) for r in rows],
                "row_count": len(rows),
                "error": None,
            }
        except Exception as exc:
            return {
                "success": False,
                "columns": [],
                "rows": [],
                "row_count": 0,
                "error": str(exc),
            }
