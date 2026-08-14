#!/usr/bin/env python3
"""Run Game Builder test case.

Maps CASE_SPEC env var (e.g. "001") to the Nth JSON file
in test_cases/ alphabetically, starts the MCP server,
then invokes the game builder crew.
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

# -- Start MCP server ----------------------------------------------------------
mcp_host = "127.0.0.1"
mcp_port = 8750
os.environ["MCP_SERVER_URL"] = f"http://{mcp_host}:{mcp_port}/sse"

mcp_proc = subprocess.Popen(
    [sys.executable, "-m", "game_builder_crew.tools.mcp_server",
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
    print("[GameBuilder] MCP server failed to start")
    mcp_proc.kill()
    sys.exit(1)
print("[GameBuilder] MCP server ready")

# -- Resolve test case ---------------------------------------------------------
test_cases_dir = ROOT / "test_cases"
json_files = sorted(f for f in os.listdir(test_cases_dir) if f.endswith(".json"))

case_spec = os.environ.get("CASE_SPEC", "001")
case_id = case_spec.split(":")[0] if ":" in case_spec else case_spec
file_index = int(case_id) - 1

if file_index < 0 or file_index >= len(json_files):
    print(f"Invalid case spec: {case_spec}. Available: 001-{len(json_files):03d}")
    mcp_proc.kill()
    sys.exit(1)

json_file = json_files[file_index]
print(f"[GameBuilder] Running case {case_id} -> {json_file}")

# -- Run the crew --------------------------------------------------------------
try:
    from game_builder_crew.main import run
    result = run(json_file)
    if result:
        print(f"[GameBuilder] Case {case_id} ({json_file}) completed")
    else:
        print(f"[GameBuilder] Case {case_id} ({json_file}) failed")
        sys.exit(1)
finally:
    mcp_proc.terminate()
    mcp_proc.wait(timeout=10)
    print("[GameBuilder] MCP server stopped")
