#!/usr/bin/env python
import sys
import json
import os
import argparse
import subprocess
import tempfile
import traceback
import time
import requests
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional
from game_builder_crew.crew import GameBuilderCrew
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Langfuse tracing setup
try:
    from langfuse import Langfuse, get_client
    from openinference.instrumentation.crewai import CrewAIInstrumentor
    from openinference.instrumentation.litellm import LiteLLMInstrumentor

    # Initialize Langfuse client
    langfuse = Langfuse(
        secret_key=os.environ.get("LANGFUSE_SECRET_KEY"),
        public_key=os.environ.get("LANGFUSE_PUBLIC_KEY"),
        host=os.environ.get("LANGFUSE_HOST", "http://localhost:3000"),
    )

    # Enable auto-instrumentation
    CrewAIInstrumentor().instrument(skip_dep_check=True)
    LiteLLMInstrumentor().instrument()

    LANGFUSE_ENABLED = True
    print("[Langfuse] Tracing enabled")
except Exception as e:
    LANGFUSE_ENABLED = False
    langfuse = None
    print(f"[Langfuse] Tracing disabled: {e}")


def _serialize_result(result: Any) -> Any:
    """
    Safely serialize results

    Convert complex result objects to a format that can be saved to JSON.
    """
    try:
        if hasattr(result, "json_dict"):
            return result.json_dict
        elif hasattr(result, "raw_output"):
            return {"raw_output": str(result.raw_output)}
        elif isinstance(result, dict):
            return result
        else:
            return {"result_string": str(result)}
    except Exception:
        return {"result_string": str(result), "serialization_note": "Fallback used"}


def save_enhanced_execution_results(
    execution_dir: Path,
    game_description: str,
    generated_code: str,
    validation_result: tuple,
    execution_metadata: dict,
    execution_time: float,
    trace_id: str = None,
):
    """
    Save execution results with timing information and trace ID
    """
    try:
        # Save all results in one call
        return save_execution_results(
            execution_dir,
            game_description,
            generated_code,
            validation_result,
            execution_metadata,
            execution_time,
            trace_id,
        )
    except Exception as e:
        print(f"⚠️ Error saving execution results: {str(e)}")
        # Fall back without execution time and trace_id
        return save_execution_results(
            execution_dir,
            game_description,
            generated_code,
            validation_result,
            execution_metadata,
        )


def retrieve_and_save_trace(trace_id: str, execution_dir: Path):
    """
    Retrieve trace from Langfuse and save to file

    Args:
        trace_id: Langfuse trace ID
        execution_dir: Directory to save trace file
    """
    if not LANGFUSE_ENABLED or not langfuse:
        return

    max_retries = 5
    retry_delay = 2  # seconds

    for attempt in range(max_retries):
        try:
            print(
                f"[Langfuse] Attempting to retrieve trace: {trace_id} (attempt {attempt + 1}/{max_retries})"
            )

            # Get authenticated client and retrieve trace
            langfuse_client = get_client()
            trace = langfuse_client.api.trace.get(trace_id)

            if trace:
                # Save trace data to JSON file
                trace_file_path = execution_dir / "langfuse_trace.json"
                with open(trace_file_path, "w", encoding="utf-8") as f:
                    json.dump(
                        trace.dict() if hasattr(trace, "dict") else trace,
                        f,
                        indent=2,
                        ensure_ascii=False,
                        default=str,
                    )
                print(f"[Langfuse] Trace saved successfully to: {trace_file_path}")
                return

        except Exception as e:
            # Check if it's a NotFoundError (trace not yet propagated)
            if "NotFoundError" in str(type(e)) or "not found" in str(e).lower():
                if attempt < max_retries - 1:
                    print(
                        f"[Langfuse] Trace not yet available, waiting {retry_delay} seconds before retry..."
                    )
                    time.sleep(retry_delay)
                    continue

            # On final attempt, save error information
            if attempt == max_retries - 1:
                error_file_path = execution_dir / "langfuse_trace_error.txt"
                with open(error_file_path, "w", encoding="utf-8") as f:
                    f.write(f"Trace ID: {trace_id}\n")
                    f.write(f"Max retries attempted: {max_retries}\n")
                    f.write(f"Final error type: {type(e).__name__}\n")
                    f.write(f"Final error message: {str(e)}\n")
                    f.write(f"Timestamp: {datetime.now().isoformat()}\n")
                    f.write(
                        f"Possible cause: Trace not yet propagated to Langfuse backend\n"
                    )
                print(
                    f"[Langfuse] Failed to retrieve trace after {max_retries} attempts: {e}"
                )
                return

    # If no trace_id provided
    print("[Langfuse] No trace ID available - execution completed without tracing")


def load_game_from_json(json_filename):
    """
    Load JSON game description file from test_cases directory
    """
    # Get project root directory path
    current_dir = Path(__file__).resolve()
    project_root = (
        current_dir.parent.parent.parent
    )  # Go up three levels to reach project root
    json_path = project_root / "test_cases" / json_filename

    if not json_path.exists():
        raise FileNotFoundError(f"JSON file does not exist: {json_path}")

    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # Assume JSON file contains game_name and description fields
    return data.get("description", str(data))


def list_available_test_cases():
    """
    List all available JSON files in test_cases directory
    """
    current_dir = Path(__file__).resolve()
    project_root = current_dir.parent.parent.parent
    test_cases_dir = project_root / "test_cases"

    if not test_cases_dir.exists():
        print("test_cases directory does not exist")
        return []

    json_files = list(test_cases_dir.glob("*.json"))
    return [f.name for f in json_files]


def validate_generated_code(code, timeout=10):
    """
    Validate if the generated Python code can execute normally
    """
    if not code or not isinstance(code, str) or code.strip() == "":
        return False, "Code is empty or format error"

    # Check if code contains basic Python structures
    if len(code.strip()) < 10:
        return False, "Code content is too short, may not be valid game code"

    # Create a temporary file to save the code
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".py", delete=False, encoding="utf-8"
    ) as temp_file:
        temp_file.write(code)
        temp_file_path = temp_file.name

    try:
        # Try to execute code - only syntax check and basic import check
        result = subprocess.run(
            [sys.executable, "-m", "py_compile", temp_file_path],
            capture_output=True,
            text=True,
            timeout=timeout,
        )

        if result.returncode == 0:
            # Further check if it can be imported (check basic syntax and dependencies)
            result = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    f'import ast; ast.parse(open("{temp_file_path}").read())',
                ],
                capture_output=True,
                text=True,
                timeout=timeout,
            )

            if result.returncode == 0:
                return True, "Code validation successful"
            else:
                return False, f"Code syntax error: {result.stderr}"
        else:
            return False, f"Code compilation error: {result.stderr}"

    except subprocess.TimeoutExpired:
        return False, "Code validation timeout"
    except Exception as e:
        return False, f"Validation process error: {str(e)}"
    finally:
        # Clean up temporary file
        try:
            os.unlink(temp_file_path)
        except:
            pass


def create_execution_directory():
    """
    Create execution result directory
    """
    current_dir = Path(__file__).resolve()
    project_root = current_dir.parent.parent.parent
    test_results_dir = project_root / "test_results"

    # Ensure test_results directory exists
    test_results_dir.mkdir(exist_ok=True)

    # Create timestamped subdirectory
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    execution_dir = test_results_dir / f"execution_{timestamp}"
    execution_dir.mkdir(exist_ok=True)

    return execution_dir


def save_execution_results(
    execution_dir,
    game_description,
    generated_code,
    validation_result,
    metadata=None,
    execution_time=None,
    trace_id=None,
):
    """
    Save execution results to specified directory
    """
    try:
        # Save game description
        with open(execution_dir / "game_description.txt", "w", encoding="utf-8") as f:
            f.write(game_description)

        # Save generated code
        with open(execution_dir / "generated_game.py", "w", encoding="utf-8") as f:
            f.write(generated_code if generated_code else "# Code generation failed")

        # Save validation result
        validation_data = {
            "validation_successful": validation_result[0],
            "validation_message": validation_result[1],
            "timestamp": datetime.now().isoformat(),
        }

        with open(execution_dir / "validation_result.json", "w", encoding="utf-8") as f:
            json.dump(validation_data, f, ensure_ascii=False, indent=2)

        # Save execution metadata (combined with enhanced metadata)
        if metadata is None:
            metadata = {}

        execution_metadata = {
            "execution_time": datetime.now().isoformat(),
            "validation_successful": validation_result[0],
            "code_length": len(generated_code) if generated_code else 0,
            **metadata,
        }

        # Add execution time if provided
        if execution_time is not None:
            execution_metadata["execution_time_seconds"] = round(execution_time, 3)

        # Add trace ID if provided
        if trace_id is not None:
            execution_metadata["trace_id"] = trace_id
        else:
            execution_metadata["trace_id"] = "No trace ID available"

        with open(
            execution_dir / "execution_metadata.json", "w", encoding="utf-8"
        ) as f:
            json.dump(execution_metadata, f, ensure_ascii=False, indent=2)

        # Create README file
        readme_content = f"""# Game Generation Result

## Execution Information
- Execution Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
- Validation Status: {'Success' if validation_result[0] else 'Failed'}
- Validation Message: {validation_result[1]}

## File Description
- `game_description.txt`: Game requirement description
- `generated_game.py`: Generated game code
- `validation_result.json`: Code validation result
- `execution_metadata.json`: Execution metadata

## How to Run the Game
If validation is successful, you can run the game with the following command:
```bash
python generated_game.py
```
"""

        with open(execution_dir / "README.md", "w", encoding="utf-8") as f:
            f.write(readme_content)

        return True, f"Results saved to: {execution_dir}"

    except Exception as e:
        return False, f"Error saving results: {str(e)}"


def extract_pure_code(crew_output):
    """
    Extract pure Python code from CrewOutput object, removing any prompt noise
    """
    # Get the raw content from CrewOutput
    if hasattr(crew_output, "raw"):
        content = crew_output.raw
    elif hasattr(crew_output, "result"):
        content = crew_output.result
    elif hasattr(crew_output, "output"):
        content = crew_output.output
    else:
        content = str(crew_output)

    # Ensure it's a string
    if not isinstance(content, str):
        content = str(content)

    # Clean the content to extract pure code
    content = content.strip()

    # Look for code blocks marked with ```python or ```
    import re

    # First try to find code blocks with python marker
    python_code_pattern = r"```python\s*\n(.*?)\n```"
    matches = re.findall(python_code_pattern, content, re.DOTALL)
    if matches:
        # Return the largest code block (most likely the complete game)
        return max(matches, key=len).strip()

    # Try to find any code blocks
    code_block_pattern = r"```\s*\n(.*?)\n```"
    matches = re.findall(code_block_pattern, content, re.DOTALL)
    if matches:
        # Return the largest code block
        return max(matches, key=len).strip()

    # If no code blocks found, try to extract code by looking for import statements
    lines = content.split("\n")
    code_start = -1
    code_end = len(lines)

    # Find the first line that looks like Python code
    for i, line in enumerate(lines):
        stripped = line.strip()
        if (
            stripped.startswith("import ")
            or stripped.startswith("from ")
            or stripped.startswith("def ")
            or stripped.startswith("class ")
            or stripped.startswith("#")
            and "python" in stripped.lower()
        ):
            code_start = i
            break

    # If we found a code start, extract from there
    if code_start >= 0:
        code_lines = lines[code_start:code_end]
        return "\n".join(code_lines).strip()

    # If all else fails, return the content as is
    return content


def fix_code_with_ai(original_code, error_message, game_description, max_retries=5):
    """
    Fix code errors using AI
    """
    current_code = original_code

    for attempt in range(max_retries):
        print(f"\nAttempt {attempt + 1} to fix code...")

        # Validate current code
        is_valid, validation_message = validate_generated_code(current_code)

        if is_valid:
            print("Code fix successful!")
            return current_code, True

        print(f"Validation failed: {validation_message}")

        # Print current code length and beginning for debugging
        if current_code:
            print(f"Current code length: {len(current_code)}")
            print(f"Code beginning: {current_code[:100]}...")
        else:
            print("Current code is empty")

        if attempt < max_retries - 1:  # Not the last attempt
            # Construct fix prompt
            fix_prompt = f"""
            Original game requirements: {game_description}
            
            Current code has error: {validation_message}
            
            Please fix the errors in the following code and ensure it runs correctly:
            
            {current_code}
            
            Please provide only the complete corrected Python code without any explanations or markdown formatting.
            """

            try:
                # Use GameBuilderCrew to fix code
                crew = GameBuilderCrew()
                try:
                    with crew.mcp_adapter as tools:
                        inputs = {"game": fix_prompt}
                        crew_result = crew.crew().kickoff(inputs=inputs)
                finally:
                    crew.stop()

                # Extract pure code from the result
                current_code = extract_pure_code(crew_result)

                print("Generated fixed version of code")

                # Verify fixed code is not empty
                if not current_code or current_code.strip() == "":
                    print("Warning: Fixed code is empty, using original code")
                    current_code = original_code

            except Exception as e:
                print(f"AI fix failed: {str(e)}")
                break

    return current_code, False


def run(json_filename=None):
    """
    Run the game building crew
    """
    start_time = time.time()

    # Replace with your inputs, it will automatically interpolate any tasks and agents information
    print("## Welcome to the Game Crew")
    print("-------------------------------")

    # Create execution result directory
    execution_dir = create_execution_directory()
    print(f"Execution results will be saved to: {execution_dir}")

    if not json_filename:
        print("Error: JSON filename is required!")
        print("\nUsage: python src/game_builder_crew/main.py --json <filename>")
        print("\nAvailable test files:")
        for file in list_available_test_cases():
            print(f"  - {file}")
        return None

    # Load game description from JSON file
    try:
        game_description = load_game_from_json(json_filename)
        inputs = {"game": game_description}
        print(f"Loaded game description from file {json_filename}")
    except FileNotFoundError as e:
        print(f"Error: {e}")
        print("Available test files:")
        for file in list_available_test_cases():
            print(f"  - {file}")
        return None

    trace_id = None
    crew_result = None
    retry_count = 0
    max_crew_retries = 2

    crew_instance = GameBuilderCrew()

    try:
        # Generate game code with Langfuse tracing and MCP lifecycle management
        with crew_instance.mcp_adapter as tools:
            if LANGFUSE_ENABLED and langfuse:
                with langfuse.start_as_current_span(
                    name="game_builder_generation"
                ) as main_span:
                    trace_id = main_span.trace_id
                    print(f"[Langfuse] Trace created with ID: {trace_id}")

                    # Retry loop
                    while retry_count <= max_crew_retries and crew_result is None:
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
                                    crew_result = crew_instance.crew().kickoff(
                                        inputs=inputs
                                    )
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
            else:
                crew_result = crew_instance.crew().kickoff(inputs=inputs)

        # Extract pure code from CrewOutput object
        generated_code = extract_pure_code(crew_result)

        print("\n\n########################")
        print("## Here is the result")
        print("########################\n")
        print("final code for the game:")
        print(generated_code)

        # Validate generated code
        print("\nValidating generated code...")
        is_valid, validation_message = validate_generated_code(generated_code)

        if is_valid:
            print("✅ Code validation successful!")
            final_code = generated_code
        else:
            print(f"❌ Code validation failed: {validation_message}")
            print("Attempting to fix code with AI...")

            # Use AI to fix code
            final_code, fixed = fix_code_with_ai(
                generated_code, validation_message, game_description
            )

            if fixed:
                print("✅ Code fix successful!")
                is_valid = True
                validation_message = "Code has been fixed and validated successfully"
            else:
                print("❌ Code fix failed, reached maximum retry limit")
                is_valid = False
                validation_message = "Code fix failed, reached maximum retry limit"

        # Calculate execution time
        execution_time = time.time() - start_time

        # Flush Langfuse data
        if LANGFUSE_ENABLED and langfuse:
            try:
                langfuse.flush()
                print("[Langfuse] Trace data flushed successfully")
            except Exception as flush_error:
                print(f"[Langfuse] Warning: Failed to flush trace: {flush_error}")

        # Retrieve and save trace if available
        if trace_id and LANGFUSE_ENABLED:
            retrieve_and_save_trace(trace_id, execution_dir)

        # Save enhanced execution results
        save_success, save_message = save_enhanced_execution_results(
            execution_dir,
            game_description,
            final_code,
            (is_valid, validation_message),
            {
                "json_filename": json_filename,
                "used_default_example": json_filename is None,
                "code_fixed": (
                    final_code != generated_code if generated_code else False
                ),
                "retry_count": retry_count,
                "total_attempts": retry_count + 1,
                "retry_info": (
                    "No retries needed"
                    if retry_count == 0
                    else f"Succeeded after {retry_count} retry(s)"
                ),
            },
            execution_time,
            trace_id,
        )

        if save_success:
            print(f"\n📁 {save_message}")
        else:
            print(f"\n❌ Save failed: {save_message}")

        return final_code if is_valid else None

    except ConnectionError as e:
        execution_time = time.time() - start_time
        error_message = (
            f"Error: Could not connect to MCP server at {crew_instance.mcp_server_url}"
        )
        print(error_message)
        print("Please ensure the MCP server is running before starting the crew.")
        print("Start the MCP server with: uv run mcp_server")
        traceback.print_exc()

        # Save results even if error occurred
        save_enhanced_execution_results(
            execution_dir,
            (
                game_description
                if "game_description" in locals()
                else "Unknown game description"
            ),
            "",
            (False, error_message),
            {
                "json_filename": json_filename,
                "error": str(e),
                "error_type": type(e).__name__,
                "mcp_server_url": crew_instance.mcp_server_url,
            },
            execution_time,
            trace_id,
        )

        return None

    except Exception as e:
        execution_time = time.time() - start_time
        error_message = f"Error during game generation: {e}"
        print(error_message)
        traceback.print_exc()

        # Save results even if error occurred
        save_enhanced_execution_results(
            execution_dir,
            (
                game_description
                if "game_description" in locals()
                else "Unknown game description"
            ),
            "",
            (False, error_message),
            {
                "json_filename": json_filename,
                "error": str(e),
                "error_type": type(e).__name__,
            },
            execution_time,
            trace_id,
        )

        return None

    finally:
        # Always clean up MCP adapter connections
        crew_instance.stop()


if __name__ == "__main__":
    """
    Main program entry point

    This is the main entry point for the Game Builder Crew system. Based on different user needs
    (normal execution, listing test cases), the system will start the corresponding mode.
    """
    parser = argparse.ArgumentParser(
        description="Game Builder Crew - Generate Game Code"
    )
    parser.add_argument(
        "--json",
        "-j",
        type=str,
        help="Specify JSON filename in test_cases directory (e.g.: snake.json)",
    )
    parser.add_argument(
        "--list", "-l", action="store_true", help="List all available test files"
    )

    args = parser.parse_args()

    try:
        if args.list:
            print("Available test files:")
            test_files = list_available_test_cases()
            if test_files:
                for file in test_files:
                    print(f"  - {file}")
            else:
                print("  No test files found")
        else:
            result = run(args.json)
            if result:
                print("\nGame generation completed successfully!")
            else:
                print("\nGame generation failed!")
    except Exception as e:
        print(f"❌ Main program execution error: {e}")
        raise
