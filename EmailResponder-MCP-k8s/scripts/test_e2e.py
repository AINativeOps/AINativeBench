#!/usr/bin/env python3
"""
Simple test script for SQL Assistant with MySQL in Kubernetes
"""
import os
import sys
from uuid import uuid4

# Add src to path
sys.path.insert(0, '/app/src')

import httpx
import json
from a2a.types import Part, TextPart

# Test configuration
SQL_GENERATION_URL = os.environ.get("SQL_GENERATION_A2A_URL", "http://sql-generation-service:11001")
COMPLIANCE_CHECKER_URL = os.environ.get("COMPLIANCE_CHECKER_A2A_URL", "http://compliance-checker-service:11002")
RESULT_INTERPRETER_URL = os.environ.get("RESULT_INTERPRETER_A2A_URL", "http://result-interpreter-service:11003")

QUESTION = "Name the score for toronto visitor and record of 29-17-8"

print("=" * 60)
print("SQL Assistant E2E Test")
print("=" * 60)
print(f"Question: {QUESTION}")
print(f"SQL Generation URL: {SQL_GENERATION_URL}")
print()

# Test: SQL Generation with correct A2A protocol
print("[Test] Calling SQL Generation Service (A2A protocol)...")
try:
    # Try with direct text content
    request = {
        "jsonrpc": "2.0",
        "id": str(uuid4()),
        "method": "message/send",
        "params": {
            "message": {
                "role": "user",
                "messageId": str(uuid4()),
                "content": QUESTION
            }
        }
    }

    response = httpx.post(
        f"{SQL_GENERATION_URL}/",
        json=request,
        timeout=120
    )
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        result = response.json()
        print(f"Full Response: {json.dumps(result, indent=2)[:1000]}...")

        # Extract SQL from result
        if "result" in result:
            result_data = result["result"]
            if isinstance(result_data, dict) and "message" in result_data:
                for part in result_data["message"].get("parts", []):
                    if part.get("kind") == "text":
                        print(f"\nSQL Generated: {part.get('text', '')}")
            elif isinstance(result_data, str):
                print(f"\nResult: {result_data[:500]}")
        elif "error" in result:
            print(f"\nError: {result['error']}")
    else:
        print(f"Error: {response.text}")
except Exception as e:
    print(f"Failed: {e}")

print()
print("[Test Complete] Check Langfuse UI for traces: http://<langfuse-host>:3000")
