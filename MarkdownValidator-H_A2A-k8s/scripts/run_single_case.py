#!/usr/bin/env python3
"""Run Markdown Validator test case.

Maps CASE_SPEC env var (e.g. "001") to the Nth .md file
in test_cases/ alphabetically, then invokes the validator crew.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
os.chdir(ROOT)

test_cases_dir = ROOT / "test_cases"
md_files = sorted(f for f in os.listdir(test_cases_dir) if f.endswith(".md"))

case_spec = os.environ.get("CASE_SPEC", "001")
case_id = case_spec.split(":")[0] if ":" in case_spec else case_spec
file_index = int(case_id) - 1

if file_index < 0 or file_index >= len(md_files):
    print(f"Invalid case spec: {case_spec}. Available: 001-{len(md_files):03d}")
    sys.exit(1)

md_file = str(test_cases_dir / md_files[file_index])
print(f"[MarkdownValidator] Running case {case_id} -> {md_file}")

sys.argv = [sys.argv[0], md_file]
from markdown_validator.main import run

run()
print(f"[MarkdownValidator] Case {case_id} ({md_files[file_index]}) completed")
