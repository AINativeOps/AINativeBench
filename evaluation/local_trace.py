"""Build and save a langfuse-compatible trace JSON from in-memory workflow data.

Bypasses Langfuse API / OTEL exporter entirely — writes directly to local disk.
"""
from __future__ import annotations

import json
import time as _time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MAX_IO_LENGTH = 5000


def _truncate(obj: Any) -> Any:
    if isinstance(obj, str):
        return obj[:MAX_IO_LENGTH]
    if isinstance(obj, (dict, list)):
        s = json.dumps(obj, ensure_ascii=False, default=str)
        if len(s) > MAX_IO_LENGTH:
            return json.loads(s[:MAX_IO_LENGTH] + '..."]}') if isinstance(obj, dict) else []
        return obj
    return str(obj)[:MAX_IO_LENGTH]


class TraceBuilder:
    """Collect workflow steps and write a trace JSON."""

    def __init__(self, name: str, trace_id: str = ""):
        import uuid

        self.name = name
        self.trace_id = trace_id or uuid.uuid4().hex
        self.steps: list[dict] = []
        self._start = _time.time()

    def add_step(
        self,
        name: str,
        step_type: str = "SPAN",
        input_data: Any = None,
        output_data: Any = None,
        start_time: float = 0,
        end_time: float = 0,
        level: str = "DEFAULT",
    ):
        self.steps.append(
            {
                "name": name,
                "type": step_type,
                "level": level,
                "startTime": datetime.fromtimestamp(
                    start_time or _time.time(), tz=timezone.utc
                ).isoformat(),
                "endTime": datetime.fromtimestamp(
                    end_time or _time.time(), tz=timezone.utc
                ).isoformat(),
                "input": _truncate(input_data),
                "output": _truncate(output_data),
            }
        )

    def save(self, out_dir: Path) -> Path:
        trace = {
            "id": self.trace_id,
            "name": self.name,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "latency": _time.time() - self._start,
            "environment": "default",
            "observations": self.steps,
        }
        out_path = out_dir / "langfuse_trace.json"
        out_path.write_text(json.dumps(trace, indent=2, ensure_ascii=False, default=str))
        return out_path
