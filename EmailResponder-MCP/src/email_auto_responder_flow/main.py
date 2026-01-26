# src/email_auto_responder_flow/main.py
#!/usr/bin/env python
import sys
import warnings
import os
import json
import time
from datetime import datetime
from pathlib import Path
from email_auto_responder_flow.crew import EmailAutoResponderFlow
from dotenv import load_dotenv

# Langfuse imports
from langfuse import Langfuse, get_client
from openinference.instrumentation.crewai import CrewAIInstrumentor
from openinference.instrumentation.litellm import LiteLLMInstrumentor
from email_auto_responder_flow.crewai_memory_tracing import setup_memory_tracing

load_dotenv()
warnings.filterwarnings("ignore", category=SyntaxWarning, module="pysbd")

# Initialize Langfuse client
langfuse = Langfuse(
    secret_key=os.environ.get("LANGFUSE_SECRET_KEY"),
    public_key=os.environ.get("LANGFUSE_PUBLIC_KEY"),
    host=os.environ.get("LANGFUSE_HOST", "http://localhost:3000"),
)

# Enable auto-instrumentation
CrewAIInstrumentor().instrument(skip_dep_check=True)
LiteLLMInstrumentor().instrument()
setup_memory_tracing(langfuse)


def run(email_index: int, mock_mode: bool = False):
    """
    Run the crew to process emails and generate responses.

    Args:
        email_index: Index of the email to process (0-based, must be >= 0)
        mock_mode: If True, read emails from test_cases instead of Gmail
    """
    # Set mock mode environment variable for tools to access
    if mock_mode:
        os.environ["MOCK_MODE"] = "true"
        print("🎭 Running in MOCK MODE - reading from test_cases")

        # Hardcoded approach: write email_index to a temp file
        # MCP server can read this file to get the current email_index
        import tempfile

        index_file = Path(tempfile.gettempdir()) / "crewai_email_index.txt"
        index_file.write_text(str(email_index))
        print(f"💾 Saved email_index to: {index_file}")
    else:
        os.environ.pop("MOCK_MODE", None)
    # Validate email_index
    if email_index < 0:
        raise ValueError(
            f"email_index must be >= 0, got {email_index}. All-email mode has been disabled."
        )
    inputs = {
        "time_filter": "in:inbox",  # No time limit, fetch all inbox emails
        "user_context": "John Doe, AI Engineer at tech company in San Francisco. Professional communication style preferred.",
        "response_style": "Professional",
        "auto_create_drafts": True,
        "email_index": email_index,
        "emails": "",
        "email_analysis": "",
    }

    start_time = datetime.now()
    trace_id = None
    result = None
    error = None
    retry_count = 0
    max_crew_retries = 2

    # Create crew instance outside try block for cleanup access
    crew_instance = EmailAutoResponderFlow()

    try:
        print("Starting email processing crew...")
        print(f"Processing email at index: {email_index}")

        # Use context manager to ensure proper MCP connection management
        with crew_instance.mcp_adapter as tools:
            # Execute with Langfuse trace and crew-level retry
            with langfuse.start_as_current_span(
                name="email_auto_responder"
            ) as main_span:
                trace_id = main_span.trace_id
                print(f"[Langfuse] Trace created with ID: {trace_id}")

                # Retry loop
                while retry_count <= max_crew_retries and result is None:
                    try:
                        retry_suffix = (
                            f" (retry {retry_count})" if retry_count > 0 else ""
                        )
                        span_name = f"crew_execution{retry_suffix}"

                        with langfuse.start_as_current_span(
                            name=span_name
                        ) as execution_span:
                            try:
                                print(
                                    f"[Crew] Starting execution attempt {retry_count + 1}/{max_crew_retries + 1}"
                                )
                                result = crew_instance.crew().kickoff(inputs=inputs)
                                print(
                                    f"[Crew] Execution attempt {retry_count + 1} succeeded"
                                )
                                execution_span.update(
                                    metadata={
                                        "completed": True,
                                        "retry_count": retry_count,
                                    }
                                )
                            except Exception as span_error:
                                # Update span with error info before re-raising
                                execution_span.update(
                                    metadata={
                                        "completed": False,
                                        "error": str(span_error),
                                        "error_type": type(span_error).__name__,
                                        "retry_count": retry_count,
                                    }
                                )
                                raise

                    except Exception as crew_error:
                        retry_count += 1
                        error_msg = str(crew_error)
                        print(
                            f"[Crew] Execution attempt {retry_count} failed: {error_msg}"
                        )

                        if retry_count <= max_crew_retries:
                            print(
                                f"[Crew] Retrying... (attempt {retry_count + 1}/{max_crew_retries + 1})"
                            )
                        else:
                            print(
                                f"[Crew] Max retries ({max_crew_retries}) reached. Giving up."
                            )
                            raise crew_error

        print("Email processing completed successfully!")
        print("=" * 50)
        print("RESULT:")
        print(result)

    except ConnectionError as e:
        error = e
        print(
            f"Error: Could not connect to MCP server at {crew_instance.mcp_server_url}"
        )
        print("Please ensure the MCP server is running before starting the crew.")
        print("Start the MCP server with: uv run mcp_server")
        raise
    except Exception as e:
        error = e
        print(f"An error occurred while running the crew: {e}")

    finally:
        end_time = datetime.now()

        # Clean up MCP adapter connections
        crew_instance.stop()

        # Flush Langfuse data
        try:
            langfuse.flush()
            print("[Langfuse] Trace data flushed successfully")
        except Exception as flush_error:
            print(f"[Langfuse] Warning: Failed to flush trace: {flush_error}")

        # Save execution info and trace
        _save_execution_info_and_trace(
            start_time=start_time,
            end_time=end_time,
            email_index=email_index,
            result=result,
            error=error,
            trace_id=trace_id,
            retry_count=retry_count,
        )

    return result


def _save_execution_info_and_trace(
    start_time: datetime,
    end_time: datetime,
    email_index: int,
    result: any,
    error: Exception = None,
    trace_id: str = None,
    retry_count: int = 0,
):
    """
    Save execution information and Langfuse trace data.

    Args:
        start_time: Execution start time
        end_time: Execution end time
        email_index: Index of processed email
        result: Execution result
        error: Error if occurred
        trace_id: Langfuse trace ID
    \"\"\" """
    # Create execution folder
    base_dir = Path("test_results")
    base_dir.mkdir(parents=True, exist_ok=True)

    timestamp = start_time.strftime("%Y%m%d_%H%M%S")
    execution_folder = base_dir / f"session_{timestamp}"
    execution_folder.mkdir(parents=True, exist_ok=True)

    # Save execution info
    execution_info = {
        "timestamp": start_time.isoformat(),
        "start_time": start_time.isoformat(),
        "end_time": end_time.isoformat(),
        "duration_seconds": (end_time - start_time).total_seconds(),
        "email_index": email_index,
        "success": error is None,
        "error": str(error) if error else None,
        "trace_id": trace_id if trace_id else "No trace ID available",
        "retry_count": retry_count,
        "total_attempts": retry_count + 1,
        "retry_info": (
            "No retries needed"
            if retry_count == 0
            else f"Succeeded after {retry_count} retry(s)"
        ),
    }

    execution_log_path = execution_folder / "execution_log.json"
    with open(execution_log_path, "w", encoding="utf-8") as f:
        json.dump(execution_info, f, indent=2, ensure_ascii=False)

    print(f"\n[Info] Execution log saved to: {execution_log_path}")

    # Retrieve and save trace data first
    trace_file_path = None
    if trace_id:
        max_retries = 5
        retry_delay = 2  # seconds
        trace_saved = False

        for attempt in range(max_retries):
            try:
                print(
                    f"[Langfuse] Attempting to retrieve trace: {trace_id} (attempt {attempt + 1}/{max_retries})"
                )

                # Get authenticated client
                langfuse_client = get_client()
                trace = langfuse_client.api.trace.get(trace_id)

                if trace:
                    # Save trace data to JSON file
                    trace_file_path = execution_folder / "langfuse_trace.json"
                    with open(trace_file_path, "w", encoding="utf-8") as f:
                        json.dump(
                            trace.dict() if hasattr(trace, "dict") else trace,
                            f,
                            indent=2,
                            ensure_ascii=False,
                            default=str,
                        )
                    print(f"[Langfuse] Trace saved successfully: {trace_file_path}")
                    trace_saved = True
                    break

            except Exception as e:
                # Handle NotFoundError with retry
                if "NotFoundError" in str(type(e)) or "not found" in str(e).lower():
                    if attempt < max_retries - 1:
                        print(
                            f"[Langfuse] Trace not yet available, waiting {retry_delay} seconds before retry..."
                        )
                        time.sleep(retry_delay)
                        continue
                    else:
                        print(
                            f"[Langfuse] Trace not found after {max_retries} attempts"
                        )
                else:
                    print(f"[Langfuse] Error retrieving trace: {e}")

                # On final attempt, save error details
                if attempt == max_retries - 1:
                    error_file_path = execution_folder / "langfuse_trace_error.txt"
                    with open(error_file_path, "w", encoding="utf-8") as f:
                        f.write(f"Trace ID: {trace_id}\n")
                        f.write(f"Max retries attempted: {max_retries}\n")
                        f.write(f"Final error type: {type(e).__name__}\n")
                        f.write(f"Final error message: {str(e)}\n")
                        f.write(f"Timestamp: {datetime.now().isoformat()}\n")
                        f.write(
                            f"Possible cause: Trace not yet propagated to Langfuse backend\n"
                        )
                    print(f"[Langfuse] Error details saved to: {error_file_path}")
    else:
        print("[Langfuse] No trace ID available - execution completed without tracing")
        # Create no trace info file
        no_trace_file_path = execution_folder / "no_trace_info.txt"
        with open(no_trace_file_path, "w", encoding="utf-8") as f:
            f.write("No trace ID was generated during execution.\n")
            f.write("Possible reasons:\n")
            f.write("1. Langfuse span creation failed\n")
            f.write("2. Environment variables not properly set\n")
            f.write("3. Langfuse service unavailable\n")
            f.write(f"Timestamp: {datetime.now().isoformat()}\n")
        print(f"[Langfuse] No trace info saved to: {no_trace_file_path}")

    # Extract and save inbox email and draft email from trace or result
    _extract_and_save_emails(execution_folder, trace_file_path, result, email_index)


def _extract_and_save_emails(
    execution_folder: Path,
    trace_file_path: Path = None,
    result: any = None,
    email_index: int = 0,
):
    """
    Extract and save inbox email and draft email from trace file or result.

    Args:
        execution_folder: Folder to save the files
        trace_file_path: Path to langfuse_trace.json file
        result: Crew execution result
        email_index: Index of processed email
    """
    inbox_email = None
    draft_email = None

    # Extract draft email directly from result (it's the final output)
    if result:
        # Handle both dict and CrewOutput objects
        result_dict = None
        if isinstance(result, dict):
            result_dict = result
        elif hasattr(result, "model_dump"):
            # Pydantic v2 method (preferred)
            result_dict = result.model_dump()
        elif hasattr(result, "dict"):
            # Pydantic v1 method (fallback)
            result_dict = result.dict()
        elif hasattr(result, "__dict__"):
            # Object with __dict__ attribute
            result_dict = result.__dict__
        else:
            # Try to convert to dict using vars()
            try:
                result_dict = vars(result)
            except:
                result_dict = None

        # Extract only the email-related fields we need
        if result_dict:
            # Priority 1: Use json_dict if available (cleanest format)
            if "json_dict" in result_dict and result_dict["json_dict"]:
                draft_email = result_dict["json_dict"]
                print(f"[Debug] Draft email extracted from result.json_dict")
            else:
                # Priority 2: Extract specific email fields
                email_fields = [
                    "email_id",
                    "thread_id",
                    "recipient",
                    "subject",
                    "body",
                    "response_type",
                ]
                draft_email = {
                    k: result_dict.get(k, "") for k in email_fields if k in result_dict
                }

                # If no email fields found, use the whole dict
                if not draft_email:
                    draft_email = result_dict

                print(f"[Debug] Draft email extracted from result")

    # Extract inbox email from trace file (primary source)
    if trace_file_path and trace_file_path.exists():
        try:
            with open(trace_file_path, "r", encoding="utf-8") as f:
                trace_data = json.load(f)

            print(f"[Debug] Trace file loaded, searching for email data...")

            # Helper function to recursively search for data in nested structures
            def search_in_dict(data, key):
                """Recursively search for a key in nested dict/list structures"""
                if isinstance(data, dict):
                    if key in data:
                        return data[key]
                    for v in data.values():
                        result = search_in_dict(v, key)
                        if result is not None:
                            return result
                elif isinstance(data, list):
                    for item in data:
                        result = search_in_dict(item, key)
                        if result is not None:
                            return result
                return None

            # Search for email_details in the entire trace structure
            email_details_data = search_in_dict(trace_data, "email_details")
            if (
                email_details_data
                and isinstance(email_details_data, list)
                and email_details_data
            ):
                idx = (
                    email_index
                    if isinstance(email_index, int)
                    and 0 <= email_index < len(email_details_data)
                    else 0
                )
                inbox_email = (
                    email_details_data[idx]
                    if idx < len(email_details_data)
                    else email_details_data[0]
                )
                if isinstance(inbox_email, dict):
                    inbox_email["email_index"] = idx
                print(f"[Debug] Inbox email extracted from trace (email_details found)")

            # If not found via email_details, try to extract from observations/output
            if not inbox_email and "observations" in trace_data:
                for obs in trace_data["observations"]:
                    if "output" in obs and obs["output"]:
                        try:
                            output_data = obs["output"]
                            # Try to parse as JSON string
                            if isinstance(output_data, str):
                                try:
                                    output_dict = json.loads(output_data)
                                    if "email_details" in output_dict:
                                        details = output_dict["email_details"]
                                        if isinstance(details, list) and details:
                                            idx = (
                                                email_index
                                                if isinstance(email_index, int)
                                                and 0 <= email_index < len(details)
                                                else 0
                                            )
                                            inbox_email = (
                                                details[idx]
                                                if idx < len(details)
                                                else details[0]
                                            )
                                            if isinstance(inbox_email, dict):
                                                inbox_email["email_index"] = idx
                                            print(
                                                f"[Debug] Inbox email extracted from observation output"
                                            )
                                            break
                                except:
                                    pass

                                # Try to parse tool output text (Fetch New Emails format)
                                if (
                                    not inbox_email
                                    and "ID:" in output_data
                                    and "From:" in output_data
                                ):
                                    import re

                                    try:
                                        email_id_match = re.search(
                                            r"🆔 ID:\s*(\S+)", output_data
                                        )
                                        from_match = re.search(
                                            r"📨 From:\s*(.+?)(?:\n|$)", output_data
                                        )
                                        subject_match = re.search(
                                            r"📝 Subject:\s*(.+?)(?:\n|$)", output_data
                                        )
                                        date_match = re.search(
                                            r"📅 Date:\s*(.+?)(?:\n|$)", output_data
                                        )
                                        preview_match = re.search(
                                            r"👀 Preview:\s*(.+?)(?:\n|$)", output_data
                                        )
                                        thread_match = re.search(
                                            r"🔗 Thread:\s*(\S+)", output_data
                                        )

                                        if email_id_match and from_match:
                                            inbox_email = {
                                                "email_id": email_id_match.group(
                                                    1
                                                ).strip(),
                                                "thread_id": (
                                                    thread_match.group(1).strip()
                                                    if thread_match
                                                    else email_id_match.group(1).strip()
                                                ),
                                                "sender": from_match.group(1).strip(),
                                                "subject": (
                                                    subject_match.group(1).strip()
                                                    if subject_match
                                                    else ""
                                                ),
                                                "date": (
                                                    date_match.group(1).strip()
                                                    if date_match
                                                    else ""
                                                ),
                                                "snippet": (
                                                    preview_match.group(1).strip()
                                                    if preview_match
                                                    else ""
                                                ),
                                                "email_index": email_index,
                                            }
                                            print(
                                                f"[Debug] Inbox email parsed from tool output text"
                                            )
                                            break
                                    except:
                                        pass
                        except:
                            continue

        except Exception as e:
            print(f"[Warning] Failed to read trace file for email extraction: {e}")

    # Save inbox_email.json
    inbox_file_path = execution_folder / "inbox_email.json"
    if inbox_email:
        with open(inbox_file_path, "w", encoding="utf-8") as f:
            json.dump(inbox_email, f, indent=2, ensure_ascii=False)
        print(f"[Info] Inbox email saved to: {inbox_file_path}")
    else:
        # Save placeholder if no inbox email found
        with open(inbox_file_path, "w", encoding="utf-8") as f:
            json.dump(
                {"note": "No inbox email data extracted", "email_index": email_index},
                f,
                indent=2,
                ensure_ascii=False,
            )
        print(
            f"[Warning] No inbox email data found, placeholder saved to: {inbox_file_path}"
        )

    # Save draft_email.json
    draft_file_path = execution_folder / "draft_email.json"
    if draft_email:
        with open(draft_file_path, "w", encoding="utf-8") as f:
            json.dump(draft_email, f, indent=2, ensure_ascii=False)
        print(f"[Info] Draft email saved to: {draft_file_path}")
    else:
        # Save placeholder if no draft email found
        with open(draft_file_path, "w", encoding="utf-8") as f:
            json.dump(
                {"note": "No draft email data extracted"},
                f,
                indent=2,
                ensure_ascii=False,
            )
        print(
            f"[Warning] No draft email data found, placeholder saved to: {draft_file_path}"
        )


if __name__ == "__main__":
    # Parse command line arguments
    import argparse

    parser = argparse.ArgumentParser(description="Email Auto Responder")
    parser.add_argument(
        "--email-index",
        type=int,
        required=True,
        help="Index of the email to process (0-based, required)",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Run in mock mode - read emails from test_cases instead of Gmail",
    )

    args = parser.parse_args()

    run(email_index=args.email_index, mock_mode=args.mock)
