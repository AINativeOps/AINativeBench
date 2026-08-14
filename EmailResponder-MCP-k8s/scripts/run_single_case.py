#!/usr/bin/env python3
"""Run Email Responder test case.

Maps CASE_SPEC env var (e.g. "001") to test_cases/001.json,
starts the MCP server, then invokes the email_auto_responder_flow in mock mode.
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.chdir(ROOT)
os.environ["MOCK_MODE"] = "true"

case_spec = os.environ.get("CASE_SPEC", "001")
case_id = case_spec.split(":")[0] if ":" in case_spec else case_spec
email_index = int(case_id) - 1  # 001 -> 0, 002 -> 1, ...

print(f"[EmailResponder] Running case {case_id} (email_index={email_index})")

# -- Start MCP server ----------------------------------------------------------
mcp_host = "127.0.0.1"
mcp_port = 8750
os.environ["MCP_SERVER_URL"] = f"http://{mcp_host}:{mcp_port}/sse"

mcp_proc = subprocess.Popen(
    [sys.executable, "-m", "email_auto_responder_flow.tools.mcp_server",
     "--port", str(mcp_port), "--host", mcp_host],
    stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
)

# Wait for MCP server to be ready ----------------------------------------------
ready = False
for i in range(30):
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(1)
        s.connect((mcp_host, mcp_port))
        s.close()
        ready = True
        break
    except (ConnectionRefusedError, OSError):
        time.sleep(1)
if not ready:
    print("[EmailResponder] MCP server failed to start")
    mcp_proc.kill()
    sys.exit(1)
print("[EmailResponder] MCP server ready")

# -- Run the crew --------------------------------------------------------------
try:
    from email_auto_responder_flow.main import run
    run(email_index=email_index, mock_mode=True)
    print(f"[EmailResponder] Case {case_id} completed")
finally:
    mcp_proc.terminate()
    mcp_proc.wait(timeout=10)
    print("[EmailResponder] MCP server stopped")
