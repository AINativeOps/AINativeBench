#!/usr/bin/env python
import sys
import os
import json
import time
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

# Langfuse imports
from langfuse import Langfuse, get_client
from openinference.instrumentation.crewai import CrewAIInstrumentor
from openinference.instrumentation.litellm import LiteLLMInstrumentor

# from langchain_openai import ChatOpenAI
from markdown_validator.crew import MarkDownValidatorCrew

# Import scoring module
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from scoring import score_validation_result


# Load environment variables from .env file
load_dotenv()

# Initialize Langfuse client
langfuse = Langfuse(
    secret_key=os.environ.get("LANGFUSE_SECRET_KEY"),
    public_key=os.environ.get("LANGFUSE_PUBLIC_KEY"),
    host=os.environ.get("LANGFUSE_HOST", "http://localhost:3000"),
)

# Enable automatic instrumentation for CrewAI and LiteLLM
CrewAIInstrumentor().instrument(skip_dep_check=True)
LiteLLMInstrumentor().instrument()


def setup_test_results_directory():
    """
    Create test_results directory in the project root if it doesn't exist.
    Returns the path to the test_results directory.
    """
    # Get the project root directory (3 levels up from this file)
    current_file = Path(__file__)
    project_root = current_file.parent.parent.parent
    test_results_dir = project_root / "test_results"

    # Create directory if it doesn't exist
    test_results_dir.mkdir(exist_ok=True)

    return test_results_dir


def create_execution_folder(test_results_dir, filename, start_time):
    """
    Create a unique folder for this execution in the test_results directory.
    Returns the path to the execution folder.
    """
    timestamp = start_time.strftime("%Y%m%d_%H%M%S")

    # Extract just the filename without path for cleaner naming
    input_filename = Path(filename).name if filename else "unknown"
    input_filename_clean = input_filename.replace(".md", "").replace(".", "_")

    folder_name = f"{timestamp}_{input_filename_clean}"
    execution_folder = test_results_dir / folder_name

    # Create the execution folder
    execution_folder.mkdir(exist_ok=True)

    return execution_folder


def extract_json_from_markdown_block(text):
    """
    Extract JSON content from markdown code blocks (```json or ```)
    """
    if not isinstance(text, str):
        return None

    # Remove markdown code block markers
    text = text.strip()

    # Handle ```json or ``` blocks
    if text.startswith("```"):
        lines = text.split("\n")
        # Remove first line (```) and last line (```)
        if len(lines) >= 3 and lines[-1].strip() == "```":
            content = "\n".join(lines[1:-1])
        else:
            # Handle case where closing ``` might be missing
            content = "\n".join(lines[1:])
    else:
        content = text

    # Try to parse the extracted content as JSON
    try:
        return json.loads(content.strip())
    except json.JSONDecodeError:
        return None


def save_execution_info(
    execution_folder, filename, start_time, end_time, result, error=None, trace_id=None, retry_count=0
):
    """
    Save execution information and results to separate files in the execution folder.
    """
    # Save execution metadata
    execution_info = {
        "input_file": filename,
        "start_time": start_time.isoformat(),
        "end_time": end_time.isoformat(),
        "duration_seconds": (end_time - start_time).total_seconds(),
        "success": error is None,
        "error": str(error) if error else None,
        "has_detailed_result": result is not None,
        "trace_id": trace_id if trace_id else "No trace ID available",
        "retry_count": retry_count,
        "total_attempts": retry_count + 1,
    }

    execution_info_path = execution_folder / "execution_info.json"
    with open(execution_info_path, "w", encoding="utf-8") as f:
        json.dump(execution_info, f, indent=2, ensure_ascii=False)

    # Save detailed result if exists
    result_file_path = None
    if result is not None:
        result_file_path = execution_folder / "validation_result.json"

        # Simplified and targeted JSON parsing logic
        try:
            parsed_result = None

            if isinstance(result, str):
                # Case 1: Direct string result
                # Try direct parsing first
                try:
                    parsed_result = json.loads(result)
                except json.JSONDecodeError:
                    # Try extracting from markdown block
                    parsed_result = extract_json_from_markdown_block(result)
                    if parsed_result is None:
                        parsed_result = {"content": result, "type": "text"}

            else:
                # Case 2: Object result - focus on 'raw' field specifically
                if hasattr(result, "__dict__"):
                    result_dict = result.__dict__

                    # Prioritize 'raw' field (as shown in your example)
                    if "raw" in result_dict and isinstance(result_dict["raw"], str):
                        parsed_result = extract_json_from_markdown_block(
                            result_dict["raw"]
                        )

                    # Fallback to other common fields
                    if parsed_result is None:
                        for field_name in ["content", "output", "result", "data"]:
                            if field_name in result_dict and isinstance(
                                result_dict[field_name], str
                            ):
                                parsed_result = extract_json_from_markdown_block(
                                    result_dict[field_name]
                                )
                                if parsed_result is not None:
                                    break

                    # If no JSON extracted, save the object as-is
                    if parsed_result is None:
                        try:
                            parsed_result = json.loads(
                                json.dumps(result_dict, default=str)
                            )
                        except (TypeError, ValueError):
                            parsed_result = {"content": str(result), "type": "object"}
                else:
                    # Handle objects without __dict__
                    str_result = str(result)
                    parsed_result = extract_json_from_markdown_block(str_result)
                    if parsed_result is None:
                        parsed_result = {"content": str_result, "type": "object"}

            # Save the parsed result
            with open(result_file_path, "w", encoding="utf-8") as f:
                json.dump(parsed_result, f, indent=2, ensure_ascii=False)

        except Exception as e:
            # Ultimate fallback: save as plain text
            result_file_path = execution_folder / "validation_result.txt"
            with open(result_file_path, "w", encoding="utf-8") as f:
                f.write(
                    f"Error processing result: {e}\n\nOriginal result:\n{str(result)}"
                )

    # Calculate score if result exists
    score_info = None
    if result is not None and result_file_path and result_file_path.exists():
        try:
            # Extract test case name from filename
            test_name = Path(filename).stem if filename else None
            if test_name:
                # Get project root directory
                project_root = Path(__file__).parent.parent.parent
                ground_truth_file = project_root / "ground_truth" / f"{test_name}.json"
                
                # Call scoring function if ground truth exists
                if ground_truth_file.exists():
                    score_info = score_validation_result(result_file_path, ground_truth_file)
        except Exception as e:
            # Graceful degradation: scoring failure does not affect main flow
            score_info = {
                "score": None,
                "error": f"Failed to calculate score: {str(e)}",
                "ground_truth_available": False
            }
    
    # Create a summary file with key information
    summary_info = {
        "execution_summary": {
            "input_file": filename,
            "timestamp": start_time.strftime("%Y-%m-%d %H:%M:%S"),
            "duration": f"{(end_time - start_time).total_seconds():.2f} seconds",
            "status": "SUCCESS" if error is None else "ERROR",
            "error_message": str(error) if error else None,
            "retry_count": retry_count,
            "total_attempts": retry_count + 1,
            "retry_info": "No retries needed" if retry_count == 0 else f"Succeeded after {retry_count} retry(s)",
        },
        "files_created": {
            "execution_info": "execution_info.json",
            "validation_result": (
                "validation_result.json" if result is not None else None
            ),
        },
        "score": score_info if score_info else {
            "score": None,
            "note": "No ground truth available or scoring failed"
        }
    }

    summary_path = execution_folder / "summary.json"
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump(summary_info, f, indent=2, ensure_ascii=False)

    return execution_folder


def run():
    """
    Run the markdown validation crew to analyze the markdown file.
    """
    # Setup test results directory
    test_results_dir = setup_test_results_directory()
    start_time = datetime.now()

    # Get the input markdown file from command line arguments
    inputs = {
        "query": "Please provide the markdown file to analyze:",
        "filename": sys.argv[1] if len(sys.argv) > 1 else None,  # Expect 'filename' key
    }

    # Check if the markdown file path is provided
    if inputs["filename"]:
        print(f"Starting markdown validation for file: {inputs['filename']}")

        # Create execution folder
        execution_folder = create_execution_folder(
            test_results_dir, inputs["filename"], start_time
        )
        print(f"Results will be saved to: {execution_folder}")

        # Create crew instance for MCP adapter lifecycle management
        crew_instance = MarkDownValidatorCrew()
        
        # Initialize retry-related variables
        trace_id = None
        crewResult = None
        retry_count = 0
        max_crew_retries = 2  # Total of 3 attempts (initial + 2 retries)
        
        try:
            # Use context manager to ensure proper MCP connection management
            with crew_instance.mcp_adapter as tools:
                # Create parent span that encompasses all retry attempts
                with langfuse.start_as_current_span(name="markdown_validation") as main_span:
                    trace_id = main_span.trace_id
                    print(f"[Langfuse] Trace created with ID: {trace_id}")
                    
                    # Retry loop: all attempts under the same trace
                    while retry_count <= max_crew_retries and crewResult is None:
                        try:
                            # Create descriptive span name for each attempt
                            retry_suffix = f" (retry {retry_count})" if retry_count > 0 else ""
                            span_name = f"crew_execution{retry_suffix}"
                            
                            # Create child span for this specific attempt
                            with langfuse.start_as_current_span(name=span_name) as execution_span:
                                try:
                                    print(f"[Crew] Starting execution attempt {retry_count + 1}/{max_crew_retries + 1}")
                                    
                                    # Execute CrewAI task
                                    crewResult = crew_instance.crew().kickoff(inputs=inputs)
                                    print(f"[Crew] Execution attempt {retry_count + 1} succeeded")
                                    execution_span.update(metadata={"completed": True, "retry_count": retry_count})
                                except Exception as span_error:
                                    # Update span with error info before re-raising
                                    execution_span.update(metadata={
                                        "completed": False,
                                        "error": str(span_error),
                                        "error_type": type(span_error).__name__,
                                        "retry_count": retry_count
                                    })
                                    raise
                                
                        except Exception as crew_error:
                            # Record failure and increment retry counter
                            retry_count += 1
                            error_msg = str(crew_error)
                            print(f"[Crew] Execution attempt {retry_count} failed: {error_msg}")
                            
                            # Check if we should retry
                            if retry_count <= max_crew_retries:
                                print(f"[Crew] Retrying... (attempt {retry_count + 1}/{max_crew_retries + 1})")
                            else:
                                print(f"[Crew] Max retries ({max_crew_retries}) reached. Giving up.")
                                raise crew_error  # Re-raise after exhausting retries

            end_time = datetime.now()
            
            # Flush Langfuse data to ensure it's sent to the server
            try:
                langfuse.flush()
                print("[Langfuse] Trace data flushed successfully")
            except Exception as flush_error:
                print(f"[Langfuse] Warning: Failed to flush trace: {flush_error}")

            # Save execution information and results with retry count
            result_folder = save_execution_info(
                execution_folder, inputs["filename"], start_time, end_time, crewResult, trace_id=trace_id, retry_count=retry_count
            )
            
            # Retrieve and save Langfuse trace data
            if trace_id:
                max_retries = 5
                retry_delay = 2  # seconds
                trace_saved = False
                
                for attempt in range(max_retries):
                    try:
                        print(f"[Langfuse] Attempting to retrieve trace: {trace_id} (attempt {attempt + 1}/{max_retries})")
                        
                        # Get Langfuse client and retrieve trace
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
                            print(f"[Langfuse] Trace saved successfully to: {trace_file_path}")
                            trace_saved = True
                            break
                    
                    except Exception as e:
                        # Check if it's a NotFoundError (trace not yet propagated)
                        if ("NotFoundError" in str(type(e)) or "not found" in str(e).lower()):
                            if attempt < max_retries - 1:
                                print(f"[Langfuse] Trace not yet available, waiting {retry_delay} seconds before retry...")
                                time.sleep(retry_delay)
                                continue
                            else:
                                print(f"[Langfuse] Trace not found after {max_retries} attempts")
                        else:
                            print(f"[Langfuse] Error retrieving trace: {e}")
                        
                        # On final failure, save error details
                        if attempt == max_retries - 1:
                            error_file_path = execution_folder / "langfuse_trace_error.txt"
                            with open(error_file_path, "w", encoding="utf-8") as f:
                                f.write(f"Trace ID: {trace_id}\n")
                                f.write(f"Max retries attempted: {max_retries}\n")
                                f.write(f"Final error type: {type(e).__name__}\n")
                                f.write(f"Final error message: {str(e)}\n")
                                f.write(f"Timestamp: {datetime.now().isoformat()}\n")
                                f.write(f"Possible cause: Trace not yet propagated to Langfuse backend\n")
                            print(f"[Langfuse] Error details saved to: {error_file_path}")
                        break
            else:
                print("[Langfuse] No trace ID available - execution completed without tracing")
                # Create no-trace information file
                no_trace_file_path = execution_folder / "no_trace_info.txt"
                with open(no_trace_file_path, "w", encoding="utf-8") as f:
                    f.write("No trace ID was generated during execution.\n")
                    f.write("Possible reasons:\n")
                    f.write("1. Langfuse span creation failed\n")
                    f.write("2. Environment variables not properly set\n")
                    f.write("3. Langfuse service unavailable\n")
                    f.write(f"Timestamp: {datetime.now().isoformat()}\n")

            print("Markdown validation completed")
            print(f"Execution details saved to: {result_folder}")
            print(f"  - Summary: {result_folder / 'summary.json'}")
            print(f"  - Execution info: {result_folder / 'execution_info.json'}")

            return crewResult

        except ConnectionError as e:
            end_time = datetime.now()
            error_msg = f"Could not connect to MCP server at {crew_instance.mcp_server_url}. Please ensure the MCP server is running before starting the crew."
            print(f"Error: {error_msg}")
            
            # Save execution information with error
            result_folder = save_execution_info(
                execution_folder,
                inputs["filename"],
                start_time,
                end_time,
                None,
                error=error_msg,
                trace_id=trace_id,
                retry_count=retry_count,
            )

            print(
                f"Error occurred during validation. Details saved to: {result_folder}"
            )
            print(f"  - Summary: {result_folder / 'summary.json'}")
            print(f"  - Execution info: {result_folder / 'execution_info.json'}")
            raise ConnectionError(error_msg) from e

        except Exception as e:
            end_time = datetime.now()

            # Save execution information with error
            result_folder = save_execution_info(
                execution_folder,
                inputs["filename"],
                start_time,
                end_time,
                None,
                error=e,
                trace_id=trace_id,
                retry_count=retry_count,
            )

            print(
                f"Error occurred during validation. Details saved to: {result_folder}"
            )
            print(f"  - Summary: {result_folder / 'summary.json'}")
            print(f"  - Execution info: {result_folder / 'execution_info.json'}")
            raise e
        
        finally:
            # Explicitly clean up MCP adapter resources
            crew_instance.stop()
    else:
        raise ValueError(
            "Error: No markdown file provided. Please provide a file path as a command-line argument."
        )


if __name__ == "__main__":
    print("## Welcome to Markdown Validator Crew")
    print("-------------------------------------")

    try:
        result = run()  # Default file path for testing
        print("\n\n########################")
        print("## Validation Report")
        print("########################\n")
        print(result)
    except Exception as e:
        print(f"An error occurred: {e}")
