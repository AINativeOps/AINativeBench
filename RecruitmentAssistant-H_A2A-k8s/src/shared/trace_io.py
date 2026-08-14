"""Shared utility for recording input/output on Langfuse spans."""

import json

MAX_IO_LENGTH = 5000


def safe_str(obj, max_len: int = MAX_IO_LENGTH) -> str:
    """Convert any object to a truncated string safe for trace I/O."""
    if obj is None:
        return ""
    if isinstance(obj, str):
        return obj[:max_len]
    try:
        s = json.dumps(obj, ensure_ascii=False, default=str)
        return s[:max_len]
    except Exception:
        return str(obj)[:max_len]


def record_span_io(span, input_data=None, output_data=None):
    """Record input/output on a Langfuse span safely."""
    try:
        if input_data is not None:
            span.update(input=safe_str(input_data))
        if output_data is not None:
            span.update(output=safe_str(output_data))
    except Exception:
        pass  # Don't break execution if tracing fails


def record_a2a_io(span, server_name: str, url: str, payload: dict, response: dict):
    """Record A2A call I/O on a span."""
    a2a_input = {
        "server": server_name,
        "url": url,
        "payload_keys": list(payload.keys()) if isinstance(payload, dict) else [],
        "payload": safe_str(payload, 3000),
    }
    a2a_output = {"response": safe_str(response, 3000)}
    record_span_io(span, a2a_input, a2a_output)
