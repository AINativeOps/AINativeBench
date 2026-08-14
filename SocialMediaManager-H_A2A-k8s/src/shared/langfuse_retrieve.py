"""Retrieve a Langfuse trace via HTTP, with local fallback when API fails."""
from __future__ import annotations

import base64
import json
import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _auth_header() -> str:
    public = os.environ.get("LANGFUSE_PUBLIC_KEY", "")
    secret = os.environ.get("LANGFUSE_SECRET_KEY", "")
    raw = f"{public}:{secret}"
    return f"Basic {base64.b64encode(raw.encode()).decode()}"


def _host() -> str:
    return os.environ.get("LANGFUSE_HOST", "http://localhost:3000")


def fetch_trace_dict(trace_id: str) -> dict[str, Any] | None:
    url = f"{_host()}/api/public/traces/{trace_id}"
    req = urllib.request.Request(url, headers={"Authorization": _auth_header()})
    try:
        resp = urllib.request.urlopen(req, timeout=30)
        return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def save_trace_json(
    trace_id: str,
    out_dir: Path,
    *,
    logger=None,
    workflow_name: str = "",
    extra: dict | None = None,
) -> bool:
    """Save langfuse_trace.json, with local fallback if API fails."""
    out_path = out_dir / "langfuse_trace.json"

    # Try Langfuse API first (up to 60s)
    import time as _time
    data = None
    for _attempt in range(10):
        try:
            data = fetch_trace_dict(trace_id)
        except Exception:
            pass
        if data is not None:
            break
        if _attempt < 9:
            _time.sleep(6)
        else:
            msg = f"[Langfuse] Failed to download trace {trace_id} after 60s, writing local fallback"
            if logger:
                logger.warning(msg)
            else:
                print(msg)

    if data is not None:
        out_path.write_text(json.dumps(data, indent=2, ensure_ascii=False, default=str))
        if logger:
            logger.info(f"[Langfuse] ✅ Trace saved to: {out_path}")
        else:
            print(f"[Langfuse] Trace saved: {trace_id}")
        return True

    # Fallback: build a minimal local trace
    name = workflow_name or os.environ.get("OTEL_SERVICE_NAME", "unknown")
    local = {
        "id": trace_id,
        "name": name,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "environment": "default",
        "source": "local_fallback",
        "metadata": extra or {},
    }
    out_path.write_text(json.dumps(local, indent=2, ensure_ascii=False))
    if logger:
        logger.info(f"[Langfuse] 📝 Local trace saved to: {out_path}")
    else:
        print(f"[Langfuse] Local trace saved: {trace_id}")
    return True
