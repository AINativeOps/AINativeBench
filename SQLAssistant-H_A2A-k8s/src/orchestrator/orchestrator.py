#!/usr/bin/env python
"""
SQL Assistant Orchestrator - A2A Version

This is the A2A-enabled version of the orchestrator that communicates
with crews via HTTP using the A2A protocol instead of direct calls.

Key differences from original orchestrator:
- Crews run as independent A2A servers on different ports
- Communication via JSONRPC 2.0 over HTTP
- Same workflow logic and interface
"""

import sys
import os
import asyncio
from pathlib import Path
from typing import Optional
import json
import argparse
import datetime
import time
import re
import httpx
from uuid import uuid4

# Add src directory to Python path if not already there
current_dir = Path(__file__).parent.parent.parent
if str(current_dir) not in sys.path:
    sys.path.insert(0, str(current_dir))

from dotenv import load_dotenv
from langfuse import propagate_attributes

from openinference.instrumentation.crewai import CrewAIInstrumentor
from openinference.instrumentation.litellm import LiteLLMInstrumentor
from opentelemetry.propagate import inject

from shared.langfuse_compat import (
    get_current_trace_id,
    get_current_observation_id,
    get_trace_by_id,
    init_langfuse_client,
    start_langfuse_span,
    LANGFUSE_PARENT_OBSERVATION_HEADER,
)
from tools.db_helper import (
    get_db_schema,
    run_query,
    clean_sql_query,
    set_database_path,
)

# Import scoring system
try:
    sys.path.insert(0, str(current_dir))
    from scoring import add_score_to_result
except ImportError:
    add_score_to_result = None

# Load environment variables
load_dotenv()

# Initialize Langfuse client and instrumentation
try:
    langfuse = init_langfuse_client()
    # Enable auto-instrumentation for CrewAI and LiteLLM
    CrewAIInstrumentor().instrument(skip_dep_check=True)
    LiteLLMInstrumentor().instrument()
    print("[Langfuse] Orchestrator client initialized with instrumentation")
except Exception as e:
    print(f"[Langfuse] Warning: Failed to initialize: {e}")
    langfuse = None

# A2A Server URLs
SQL_GENERATION_URL = os.getenv("SQL_GENERATION_A2A_URL", "http://localhost:10001")
COMPLIANCE_CHECKER_URL = os.getenv(
    "COMPLIANCE_CHECKER_A2A_URL", "http://localhost:10002"
)
RESULT_INTERPRETER_URL = os.getenv(
    "RESULT_INTERPRETER_A2A_URL", "http://localhost:10003"
)


def _is_compliance_passed(compliance_report: str) -> bool:
    """Accept PASS verdicts from plain text or markdown-styled reports."""
    normalized = compliance_report.lower()
    if "approved" in normalized or "safe" in normalized:
        return True

    compact = re.sub(r"[^a-z]+", " ", normalized)
    compact = re.sub(r"\s+", " ", compact).strip()
    return "verdict pass" in compact


async def call_a2a_server(
    server_url: str, data: dict, server_name: str = "unknown", timeout: float = None
) -> dict:
    """
    Call an A2A server with JSONRPC 2.0 protocol.
    Creates an independent span for HTTP call to improve observability.

    Args:
        server_url: URL of the A2A server
        data: Input data to send (will be JSON-encoded)
        server_name: Name of the server for span naming
        timeout: Request timeout in seconds

    Returns:
        dict: Parsed response data from the server

    Raises:
        Exception: If request fails or returns error
    """

    # Internal function to execute the actual HTTP call
    async def _execute_call():
        # Construct JSONRPC 2.0 request
        request = {
            "jsonrpc": "2.0",
            "id": str(uuid4()),
            "method": "message/send",
            "params": {
                "message": {
                    "role": "user",
                    "messageId": str(uuid4()),
                    "parts": [{"kind": "text", "text": json.dumps(data)}],
                }
            },
        }

        # Send HTTP POST request with trace context
        async with httpx.AsyncClient(timeout=timeout) as client:
            # Prepare headers and inject trace context
            headers = {"Content-Type": "application/json"}
            if langfuse:
                inject(headers)  # Add traceparent header for W3C Trace Context
                current_observation_id = get_current_observation_id(langfuse)
                if current_observation_id:
                    headers[LANGFUSE_PARENT_OBSERVATION_HEADER] = (
                        current_observation_id
                    )
                if "traceparent" in headers:
                    print(
                        f"[Trace] Propagating trace context to {server_name}: {headers['traceparent'][:50]}..."
                    )
                else:
                    print(
                        f"[Trace] Warning: No traceparent header generated for {server_name}"
                    )

            response = await client.post(server_url, json=request, headers=headers)

            if response.status_code != 200:
                raise Exception(f"HTTP error {response.status_code}: {response.text}")

            result = response.json()

            # Check for JSONRPC error
            if "error" in result:
                raise Exception(f"JSONRPC error: {result['error']}")

            # Extract result from response
            if "result" not in result:
                raise Exception(f"Invalid response format: {result}")

            result_data = result["result"]

            # Extract artifacts
            if "artifacts" in result_data and len(result_data["artifacts"]) > 0:
                artifact = result_data["artifacts"][0]
                if "parts" in artifact and len(artifact["parts"]) > 0:
                    text = artifact["parts"][0].get("text", "")
                    return json.loads(text), response.status_code

            return {}, response.status_code

    # Wrap HTTP call with independent span for observability
    if langfuse:
        span_name = f"a2a_call_{server_name.lower().replace(' ', '_')}"
        with start_langfuse_span(langfuse, span_name) as span:
            try:
                # Record call metadata
                span.update(
                    metadata={
                        "server_name": server_name,
                        "url": server_url,
                        "payload_keys": list(data.keys()),
                    }
                )

                # Execute HTTP call
                result, status_code = await _execute_call()

                # Record response status
                span.update(metadata={"http_status": status_code})

                return result
            except Exception as e:
                # Record error in span
                span.update(
                    metadata={
                        "error": str(e),
                        "error_type": type(e).__name__,
                    }
                )
                raise
    else:
        # No tracing, execute directly
        result, _ = await _execute_call()
        return result


def run_complete_workflow(
    db_path, user_input, result_folder=None, question_metadata=None
):
    """
    Run the complete SQL assistant workflow using A2A servers.

    This function communicates with three A2A servers:
    1. SQL Generation Server (10001): Generates and reviews SQL
    2. Compliance Checker Server (10002): Checks compliance
    3. Result Interpreter Server (10003): Interprets results

    Args:
        db_path: Path to the SQLite database
        user_input: Natural language query from user
        result_folder: Optional folder to save execution results
        question_metadata: Optional dict with 'difficulty' and 'category' fields

    Returns:
        dict: Complete result data including SQL queries, compliance report, and interpretation
    """
    import asyncio

    # Run the async workflow
    return asyncio.run(
        _run_complete_workflow_async(
            db_path, user_input, result_folder, question_metadata
        )
    )


async def _run_complete_workflow_async(
    db_path, user_input, result_folder=None, question_metadata=None
):
    """Async implementation of the complete workflow."""
    log_messages = []
    trace_id = None
    start_time = datetime.datetime.now()

    # Orchestrator-level retry configuration (for exceptions)
    max_crew_retries = int(os.getenv("MAX_CREW_RETRIES", "2"))
    retry_count = 0
    workflow_result = None

    # Business logic retry configuration (for compliance failures)
    max_business_retries = 2  # Max 2 retries (3 total attempts)

    # Initialize variables
    reviewed_sql = ""
    compliance_report = ""
    query_result = ""
    business_interpretation = ""

    # Check if database exists
    if not os.path.exists(db_path):
        error_msg = f"Database file {db_path} does not exist. Please ensure the database is available."
        log_messages.append(f"ERROR: {error_msg}")
        raise FileNotFoundError(error_msg)

    log_messages.append(f"Using database: {db_path}")
    log_messages.append(f"User input: {user_input}")

    try:
        # Use Langfuse context manager
        if langfuse:
            with start_langfuse_span(langfuse, "sql_assistant_workflow_a2a") as span:
                with propagate_attributes(
                    trace_name="sql_assistant_workflow_a2a",
                    as_baggage=True,
                ):
                    trace_id = get_current_trace_id(span)
                    print(f"[Langfuse] Trace created with ID: {trace_id}")

                    span.update(
                        metadata={
                            "user_input": user_input[:100],
                            "max_crew_retries": max_crew_retries,
                            "mode": "A2A",
                        }
                    )

                    # Orchestrator-level retry loop (for exceptions)
                    while retry_count <= max_crew_retries and workflow_result is None:
                        try:
                            orchestrator_suffix = (
                                f" (retry {retry_count})" if retry_count > 0 else ""
                            )

                            with start_langfuse_span(
                                langfuse, f"a2a_execution{orchestrator_suffix}"
                            ) as execution_span:
                                print(
                                    f"[Orchestrator] Execution attempt {retry_count + 1}/{max_crew_retries + 1}"
                                )

                                execution_span.update(
                                    metadata={
                                        "orchestrator_attempt": retry_count + 1,
                                        "is_orchestrator_retry": retry_count > 0,
                                    }
                                )

                                business_retry_count = 0
                                previous_attempts = []
                                compliance_passed = False

                                while business_retry_count <= max_business_retries:
                                    attempt_num = business_retry_count + 1
                                    business_suffix = (
                                        f" (business_retry {business_retry_count})"
                                        if business_retry_count > 0
                                        else ""
                                    )

                                    print(
                                        f"[Business Logic] Attempt {attempt_num}/{max_business_retries + 1}"
                                    )

                                    with start_langfuse_span(
                                        langfuse, f"generate_sql{business_suffix}"
                                    ) as sql_span:
                                        log_messages.append(
                                            f"Step 1 (Attempt {attempt_num}): Calling SQL Generation A2A Server..."
                                        )
                                        print(f"[A2A] Calling {SQL_GENERATION_URL}...")

                                        sql_input = {"user_input": user_input}
                                        if previous_attempts:
                                            context_info = "\n\nPrevious failed attempts:\n"
                                            for i, prev in enumerate(previous_attempts, 1):
                                                context_info += f"\nAttempt {i}:\n"
                                                context_info += f"SQL: {prev['sql'][:200]}\n"
                                                context_info += f"Compliance Issue: {prev['compliance_report'][:300]}\n"
                                            sql_input["previous_attempts_context"] = (
                                                context_info
                                            )
                                            log_messages.append(
                                                f"Including context from {len(previous_attempts)} previous attempt(s)"
                                            )
                                        else:
                                            sql_input["previous_attempts_context"] = ""

                                        generation_response = await call_a2a_server(
                                            SQL_GENERATION_URL,
                                            sql_input,
                                            server_name="sql_generation",
                                        )

                                        reviewed_sql = clean_sql_query(
                                            generation_response.get(
                                                "reviewed_sqlquery", ""
                                            )
                                        )
                                        log_messages.append(
                                            f"Generated & Reviewed SQL: {reviewed_sql}"
                                        )
                                        print(
                                            f"[A2A] Received SQL: {reviewed_sql[:100]}..."
                                        )

                                        sql_span.update(
                                            metadata={
                                                "sql_query": reviewed_sql[:200],
                                                "has_context": len(previous_attempts) > 0,
                                                "business_attempt": attempt_num,
                                            }
                                        )

                                    with start_langfuse_span(
                                        langfuse, f"check_compliance{business_suffix}"
                                    ) as compliance_span:
                                        log_messages.append(
                                            "Step 2: Calling Compliance Checker A2A Server..."
                                        )
                                        print(
                                            f"[A2A] Calling {COMPLIANCE_CHECKER_URL}..."
                                        )

                                        compliance_response = await call_a2a_server(
                                            COMPLIANCE_CHECKER_URL,
                                            {"reviewed_sqlquery": reviewed_sql},
                                            server_name="compliance_checker",
                                        )

                                        compliance_report = compliance_response.get(
                                            "compliance_report", ""
                                        ).strip()
                                        log_messages.append(
                                            f"Compliance report: {compliance_report}"
                                        )
                                        print(
                                            f"[A2A] Compliance: {compliance_report[:100]}..."
                                        )

                                        compliance_passed = _is_compliance_passed(
                                            compliance_report
                                        )

                                        compliance_span.update(
                                            metadata={
                                                "approved": compliance_passed,
                                                "business_attempt": attempt_num,
                                            }
                                        )

                                    if compliance_passed:
                                        print(
                                            f"[Business Logic] Compliance passed on attempt {attempt_num}"
                                        )
                                        break
                                    if business_retry_count < max_business_retries:
                                        previous_attempts.append(
                                            {
                                                "sql": reviewed_sql,
                                                "compliance_report": compliance_report,
                                                "attempt_number": attempt_num,
                                            }
                                        )
                                        log_messages.append(
                                            f"⚠️  Compliance check failed on attempt {attempt_num}. Will retry with context..."
                                        )
                                        print(
                                            f"[Business Logic] Compliance failed. Retry {business_retry_count + 1}/{max_business_retries}"
                                        )
                                        business_retry_count += 1
                                    else:
                                        print(
                                            f"[Business Logic] Max attempts ({max_business_retries + 1}) reached"
                                        )
                                        break

                                log_messages.append("Step 3: Executing SQL query...")
                                if compliance_passed:
                                    query_result = run_query(reviewed_sql, db_path)
                                    log_messages.append(f"Query result:\n{query_result}")
                                    print(f"[A2A] Query executed successfully")

                                    with start_langfuse_span(
                                        langfuse, "interpret_results"
                                    ) as interpret_span:
                                        log_messages.append(
                                            "Step 4: Calling Result Interpreter A2A Server..."
                                        )
                                        print(
                                            f"[A2A] Calling {RESULT_INTERPRETER_URL}..."
                                        )

                                        interpretation_response = await call_a2a_server(
                                            RESULT_INTERPRETER_URL,
                                            {
                                                "user_input": user_input,
                                                "reviewed_sqlquery": reviewed_sql,
                                                "query_result": query_result,
                                            },
                                            server_name="result_interpreter",
                                        )

                                        title = interpretation_response.get(
                                            "title", "Query Results"
                                        )
                                        summary = interpretation_response.get(
                                            "summary", ""
                                        )
                                        insights = interpretation_response.get(
                                            "insights", ""
                                        )
                                        recommendations = interpretation_response.get(
                                            "recommendations", ""
                                        )

                                        business_interpretation = (
                                            f"# {title}\n\n{summary}\n\n## Insights\n{insights}\n\n## Recommendations\n{recommendations}"
                                        )
                                        log_messages.append(
                                            f"Business interpretation:\n{business_interpretation}"
                                        )
                                        print(f"[A2A] Interpretation received")

                                        interpret_span.update(metadata={"title": title})
                                else:
                                    log_messages.append(
                                        f"❌ SQL query failed compliance check after {business_retry_count + 1} attempts."
                                    )
                                    query_result = (
                                        f"Query not executed due to compliance issues after {business_retry_count + 1} attempts"
                                    )
                                    business_interpretation = (
                                        "Interpretation not available, query was not executed"
                                    )

                                execution_span.update(
                                    metadata={
                                        "business_retry_count": business_retry_count,
                                        "total_business_attempts": business_retry_count
                                        + 1,
                                        "compliance_passed": compliance_passed,
                                        "compliance_failures": len(previous_attempts),
                                    }
                                )

                                workflow_result = True
                                print(
                                    f"[Orchestrator] Execution attempt {retry_count + 1} completed"
                                )

                        except Exception as crew_error:
                            retry_count += 1
                            error_msg = str(crew_error)
                            print(
                                f"[Orchestrator] Execution attempt {retry_count} failed with exception: {error_msg}"
                            )
                            log_messages.append(
                                f"Orchestrator attempt {retry_count} failed: {error_msg}"
                            )

                            if retry_count <= max_crew_retries:
                                print(
                                    f"[Orchestrator] Retrying... (attempt {retry_count + 1}/{max_crew_retries + 1})"
                                )
                                reviewed_sql = ""
                                compliance_report = ""
                                query_result = ""
                                business_interpretation = ""
                            else:
                                print(
                                    f"[Orchestrator] Max retries ({max_crew_retries}) reached. Giving up."
                                )
                                raise crew_error

                    span.update(
                        metadata={
                            "completed": True,
                            "orchestrator_retry_count": retry_count,
                            "total_orchestrator_attempts": retry_count + 1,
                        }
                    )
        else:
            # Fallback: Run without tracing
            print("[Langfuse] Running without tracing")
            while retry_count <= max_crew_retries and workflow_result is None:
                try:
                    print(
                        f"[A2A] Starting execution attempt {retry_count + 1}/{max_crew_retries + 1}"
                    )

                    generation_response = await call_a2a_server(
                        SQL_GENERATION_URL,
                        {"user_input": user_input},
                        server_name="sql_generation",
                    )
                    reviewed_sql = clean_sql_query(
                        generation_response.get("reviewed_sqlquery", "")
                    )

                    compliance_response = await call_a2a_server(
                        COMPLIANCE_CHECKER_URL,
                        {"reviewed_sqlquery": reviewed_sql},
                        server_name="compliance_checker",
                    )
                    compliance_report = compliance_response.get(
                        "compliance_report", ""
                    ).strip()

                    if _is_compliance_passed(compliance_report):
                        query_result = run_query(reviewed_sql, db_path)
                        interpretation_response = await call_a2a_server(
                            RESULT_INTERPRETER_URL,
                            {
                                "user_input": user_input,
                                "reviewed_sqlquery": reviewed_sql,
                                "query_result": query_result,
                            },
                            server_name="result_interpreter",
                        )
                        title = interpretation_response.get("title", "Query Results")
                        summary = interpretation_response.get("summary", "")
                        insights = interpretation_response.get("insights", "")
                        recommendations = interpretation_response.get(
                            "recommendations", ""
                        )
                        business_interpretation = f"# {title}\n\n{summary}\n\n## Insights\n{insights}\n\n## Recommendations\n{recommendations}"
                    else:
                        query_result = "Query not executed due to compliance issues"
                        business_interpretation = (
                            "Interpretation not available, query was not executed"
                        )

                    workflow_result = True
                except Exception as crew_error:
                    retry_count += 1
                    if retry_count > max_crew_retries:
                        raise crew_error

    except Exception as span_error:
        print(f"[Langfuse] Failed to create span: {span_error}")
        raise

    # Ensure all trace data is sent to Langfuse server
    if langfuse:
        try:
            langfuse.flush()
            print("[Langfuse] Trace data flushed successfully")
        except Exception as flush_error:
            print(f"[Langfuse] Failed to flush trace: {flush_error}")
            # Continue anyway, don't block the workflow
        # Wait for async spans to complete
        import asyncio

        await asyncio.sleep(1.0)

    end_time = datetime.datetime.now()

    # Prepare result data
    result_data = {
        "user_input": user_input,
        "raw_sql": "",  # Not available in A2A mode
        "reviewed_sql": reviewed_sql,
        "compliance_report": compliance_report,
        "query_result": query_result,
        "business_interpretation": business_interpretation,
        "database_path": db_path,
        "execution_time": end_time.isoformat(),
        "trace_id": trace_id if trace_id else "No trace ID available",
        "orchestrator_retry_count": retry_count,
        "total_orchestrator_attempts": retry_count + 1,
        "retry_info": (
            "No orchestrator retries needed"
            if retry_count == 0
            else f"Succeeded after {retry_count} orchestrator retry(s)"
        ),
        "mode": "A2A",
    }

    # Add question metadata if provided
    if question_metadata:
        result_data["difficulty"] = question_metadata.get("difficulty", "Unknown")
        result_data["category"] = question_metadata.get("category", "Unknown")

    # Calculate and add score
    if add_score_to_result:
        try:
            result_data = add_score_to_result(result_data)
        except Exception as e:
            result_data["score"] = {
                "error": f"Scoring failed: {str(e)}",
                "total_score": 0,
                "grade": "N/A",
            }

    # Save execution info if result folder is provided
    if result_folder:
        from orchestrator import save_execution_info

        save_execution_info(
            result_folder,
            start_time,
            end_time,
            result_data,
            trace_id=trace_id,
            retry_count=retry_count,
        )

    return result_data


def _update_env_db_path(db_path: str):
    """
    Update .env file with database path for MCP server cross-process access.

    This allows MCP server running in a separate terminal to access the
    database path set by the main application.
    """
    try:
        # Find project root
        project_root = Path(__file__).parent.parent.parent
        env_file = project_root / ".env"

        # Convert to absolute path
        if not os.path.isabs(db_path):
            db_path = os.path.abspath(db_path)

        env_var = "SQL_ASSISTANT_DB_PATH"

        # Read existing .env content
        env_lines = []
        db_path_found = False

        if env_file.exists():
            with open(env_file, "r") as f:
                for line in f:
                    if line.startswith(f"{env_var}="):
                        env_lines.append(f"{env_var}={db_path}\n")
                        db_path_found = True
                    else:
                        env_lines.append(line)

        # Add if not found
        if not db_path_found:
            env_lines.append(f"{env_var}={db_path}\n")

        # Write back
        with open(env_file, "w") as f:
            f.writelines(env_lines)

    except Exception as e:
        # Silent fail - not critical if .env update fails
        print(f"⚠️  Warning: Could not update .env file: {e}")


def _list_test_case_ids() -> list[str]:
    """Return sorted test case directory names under test_cases/."""
    test_cases_root = Path(__file__).parent.parent.parent / "test_cases"
    return sorted(path.name for path in test_cases_root.iterdir() if path.is_dir())


def _resolve_test_case_id(test_case: Optional[str], test_case_index: Optional[int]) -> str:
    """Resolve test case by explicit ID or indexed position."""
    available_cases = _list_test_case_ids()

    if test_case is not None:
        if test_case not in available_cases:
            raise ValueError(
                f"Unknown test case '{test_case}'. Available range: "
                f"{available_cases[0]} - {available_cases[-1]}"
            )
        return test_case

    if test_case_index is None:
        raise ValueError("Either --test-case or --test-case-index is required")

    if test_case_index < 0 or test_case_index >= len(available_cases):
        raise ValueError(
            f"Test case index {test_case_index} out of range "
            f"(max: {len(available_cases) - 1})"
        )

    return available_cases[test_case_index]


def _load_questions(test_case_id: str):
    """Load questions and metadata for a test case."""
    test_case_dir = Path(__file__).parent.parent.parent / "test_cases" / test_case_id
    questions_file = test_case_dir / "questions.json"

    if not questions_file.exists():
        raise FileNotFoundError(f"Questions file not found: {questions_file}")

    with open(questions_file, "r", encoding="utf-8") as f:
        data = json.load(f)
        if isinstance(data, dict) and "questions" in data:
            return test_case_dir, data["questions"], data.get("metadata", {})
        if isinstance(data, list):
            return test_case_dir, data, {}
        raise ValueError(f"Invalid questions format in {questions_file}")


def _save_execution_outputs(result: dict, test_case_id: str, question_index: int) -> Path:
    """Persist workflow outputs for a single question run."""
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    result_folder = (
        Path(__file__).parent.parent.parent
        / "test_results"
        / f"run_{timestamp}_case_{test_case_id}_q_{question_index:02d}"
    )
    result_folder.mkdir(parents=True, exist_ok=True)

    result_file = result_folder / "execution_log.json"
    with open(result_file, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    log_file = result_folder / "result.md"
    with open(log_file, "w", encoding="utf-8") as f:
        f.write(f"User Input: {result.get('user_input', 'N/A')}\n")
        f.write(f"Reviewed SQL: {result.get('reviewed_sql', 'N/A')}\n")
        f.write(f"Compliance Report: {result.get('compliance_report', 'N/A')}\n")
        f.write(f"Query Result: {result.get('query_result', 'N/A')}\n")
        f.write(
            f"Business Interpretation: {result.get('business_interpretation', 'N/A')}\n"
        )

    trace_id = result.get("trace_id")
    if trace_id and trace_id != "No trace ID available":
        try:
            trace = get_trace_by_id(langfuse, trace_id)
            if trace:
                trace_file = result_folder / "langfuse_trace.json"
                with open(trace_file, "w", encoding="utf-8") as f:
                    json.dump(
                        trace.dict() if hasattr(trace, "dict") else trace,
                        f,
                        indent=2,
                        ensure_ascii=False,
                        default=str,
                    )
                print(f"[Langfuse] Trace saved: {trace_id}")
        except Exception as e:
            print(f"[Langfuse] Failed to save trace: {e}")

    return result_folder


def _run_single_question(
    test_case_id: str,
    db_path: str,
    question_index: int,
    question: dict,
    question_metadata: Optional[dict],
) -> dict:
    """Run one workflow question and persist outputs."""
    user_input = question.get("question", "")

    print(f"Test Case: {test_case_id}")
    print(f"Question {question_index}: {user_input[:100]}...")
    print()

    result = run_complete_workflow(
        db_path=db_path,
        user_input=user_input,
        result_folder=None,
        question_metadata=question_metadata,
    )

    if not result:
        raise RuntimeError("Workflow execution failed - no results returned")

    result_folder = _save_execution_outputs(result, test_case_id, question_index)
    print(f"\n📊 Results saved to: {result_folder}")
    print("=" * 60)

    return {
        "question_index": question_index,
        "result_folder": str(result_folder),
        "trace_id": result.get("trace_id"),
        "success": True,
    }


def main():
    """Main entry point for command-line execution."""
    parser = argparse.ArgumentParser(
        description="SQL Assistant Orchestrator - A2A Version"
    )
    case_group = parser.add_mutually_exclusive_group(required=True)
    case_group.add_argument(
        "--test-case", type=str, help="Test case ID (e.g., 001, 002)"
    )
    case_group.add_argument(
        "--test-case-index",
        type=int,
        help="0-based index into the sorted test_cases directory list",
    )
    parser.add_argument(
        "--question-index",
        type=int,
        help="Question index (0-based). Omit when using --all-questions.",
    )
    parser.add_argument(
        "--all-questions",
        action="store_true",
        help="Run all questions in the selected test case sequentially",
    )

    args = parser.parse_args()

    if not args.all_questions and args.question_index is None:
        parser.error("--question-index is required unless --all-questions is set")
    if args.all_questions and args.question_index is not None:
        parser.error("--question-index cannot be combined with --all-questions")

    # Print header
    print("SQL Assistant Orchestrator - A2A Version")
    print("=" * 60)
    print("This orchestrator communicates with A2A servers:")
    print(f"  - SQL Generation: {SQL_GENERATION_URL}")
    print(f"  - Compliance Checker: {COMPLIANCE_CHECKER_URL}")
    print(f"  - Result Interpreter: {RESULT_INTERPRETER_URL}")
    print("=" * 60)
    print()

    # Run the workflow
    try:
        test_case_id = _resolve_test_case_id(args.test_case, args.test_case_index)
        test_case_dir, questions, question_metadata = _load_questions(test_case_id)
        db_path = str(test_case_dir / "database.sqlite")

        # Set database path for MCP tools (in-process and cross-process)
        set_database_path(db_path)
        _update_env_db_path(db_path)

        if args.all_questions:
            print(
                f"Running all {len(questions)} questions for test case {test_case_id}"
            )
            print()
            run_summaries = []
            failures = []
            for question_index, question in enumerate(questions):
                print("-" * 60)
                try:
                    run_summaries.append(
                        _run_single_question(
                            test_case_id=test_case_id,
                            db_path=db_path,
                            question_index=question_index,
                            question=question,
                            question_metadata=question_metadata,
                        )
                    )
                except Exception as e:
                    print(f"❌ Question {question_index} failed: {e}")
                    failures.append(
                        {
                            "question_index": question_index,
                            "error": str(e),
                        }
                    )

            summary = {
                "test_case": test_case_id,
                "question_count": len(questions),
                "success_count": len(run_summaries),
                "failure_count": len(failures),
                "runs": run_summaries,
                "failures": failures,
            }
            print("\n" + "=" * 60)
            print("Batch summary")
            print(json.dumps(summary, ensure_ascii=False, indent=2))
            print("=" * 60)
            sys.exit(0 if not failures else 1)

        if args.question_index >= len(questions):
            print(
                f"❌ Question index {args.question_index} out of range "
                f"(max: {len(questions)-1})"
            )
            sys.exit(1)

        _run_single_question(
            test_case_id=test_case_id,
            db_path=db_path,
            question_index=args.question_index,
            question=questions[args.question_index],
            question_metadata=question_metadata,
        )

        print("\n" + "=" * 60)
        print("✅ Execution completed successfully")
        print("=" * 60)
        sys.exit(0)

    except Exception as e:
        print("\n" + "=" * 60)
        print(f"❌ Execution failed: {e}")
        print("=" * 60)
        import traceback

        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
