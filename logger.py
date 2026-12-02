from __future__ import annotations

"""
Structured JSON logger for the NL-SQL Agent.


Every agent run produces a log entry capturing:
- The input question
- Each tool call with its inputs, outputs, and timing
- Token usage per LLM call
- The final output (answer + SQL + result)
- Total cost: wall-clock time and tokens

Logs are written as individual JSON files and appended to a combined JSONL file
for easy batch analysis in Phase 2.
"""

import json
import os
import time
from datetime import datetime, timezone
from uuid import uuid4


class AgentLogger:
    """Writes one structured JSON log per agent run."""

    def __init__(self, log_dir: str = "logs"):
        self.log_dir = log_dir
        os.makedirs(log_dir, exist_ok=True)
        self._run = None
        self._start_time = None

    # ------------------------------------------------------------------
    # Run lifecycle
    # ------------------------------------------------------------------

    def start_run(self, question: str) -> str:
        """Begin a new run. Returns the run_id."""
        run_id = str(uuid4())[:8]
        self._run = {
            "run_id": run_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "input": question,
            "steps": [],
            "total_tokens": {"prompt": 0, "completion": 0, "total": 0},
            "total_duration_ms": 0,
            "status": "running",
            "error": None,
            "output": None,
        }
        self._start_time = time.perf_counter()
        return run_id

    def log_tool_call(
        self,
        tool_name: str,
        tool_input: dict,
        tool_output: dict,
        duration_ms: float,
        tokens: dict | None = None,
    ):
        """Record one tool call inside the current run."""
        step = {
            "step": len(self._run["steps"]) + 1,
            "tool": tool_name,
            "input": tool_input,
            "output": tool_output,
            "duration_ms": round(duration_ms, 2),
        }
        if tokens:
            step["tokens"] = tokens
            for key in ("prompt", "completion", "total"):
                self._run["total_tokens"][key] += tokens.get(key, 0)
        self._run["steps"].append(step)

    def end_run(
        self, output: dict, status: str = "success", error: str | None = None
    ) -> dict:
        """Finalize the run, write the log file, and return the log dict."""
        elapsed_ms = (time.perf_counter() - self._start_time) * 1000
        self._run["total_duration_ms"] = round(elapsed_ms, 2)
        self._run["output"] = output
        self._run["status"] = status
        self._run["error"] = error

        self._flush()
        result = self._run
        self._run = None
        return result

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _flush(self):
        """Write the current run to disk."""
        run_id = self._run["run_id"]
        date_str = datetime.now().strftime("%Y%m%d")

        # Individual log file
        path = os.path.join(self.log_dir, f"{date_str}_{run_id}.json")
        with open(path, "w") as f:
            json.dump(self._run, f, indent=2, default=str)

        # Append to combined JSONL for batch analysis
        combined = os.path.join(self.log_dir, f"{date_str}_combined.jsonl")
        with open(combined, "a") as f:
            f.write(json.dumps(self._run, default=str) + "\n")
