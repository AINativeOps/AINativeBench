import os
import shutil
import json
import argparse
import sys
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional

from dotenv import load_dotenv

# Langfuse imports
from langfuse import Langfuse, get_client
from openinference.instrumentation.crewai import CrewAIInstrumentor
from openinference.instrumentation.litellm import LiteLLMInstrumentor

# Crew imports
sys.path.insert(0, str(Path(__file__).parent.parent))
from crews import IdeaExpansionCrew, TemplateSelectionCrew, ContentCreationCrew
from crews.crewai_memory_tracing import setup_memory_tracing

# HTML Validator
from tools.html_validator import validate_html_file, generate_validation_report

# Load environment variables
load_dotenv()

# Initialize Langfuse client with error handling
try:
    langfuse = Langfuse(
        secret_key=os.environ.get("LANGFUSE_SECRET_KEY"),
        public_key=os.environ.get("LANGFUSE_PUBLIC_KEY"),
        host=os.environ.get("LANGFUSE_HOST", "http://localhost:3001"),
    )
    # Enable automatic instrumentation
    CrewAIInstrumentor().instrument(skip_dep_check=True)
    LiteLLMInstrumentor().instrument()
    setup_memory_tracing(langfuse)
    print("[Langfuse] Client initialized with memory tracing")
except Exception as e:
    print(f"[Langfuse] Warning: Failed to initialize: {e}")
    langfuse = None


class LandingPageCrew:
    """Simplified orchestrator class for HTML landing page generation"""

    def __init__(self, idea):
        self.idea = idea

    def run(self):
        """Execute the simplified landing page generation workflow"""
        expanded_idea = self.runExpandIdeaCrew(self.idea)
        template_name = self.runChooseTemplateCrew(expanded_idea)
        self.runCreateContentCrew(expanded_idea, template_name)

    def runExpandIdeaCrew(self, idea):
        """Execute idea expansion"""
        def _execute():
            crew_instance = IdeaExpansionCrew()
            try:
                inputs1 = {"idea": str(idea)}
                with crew_instance.mcp_adapter as tools:
                    expanded_idea = crew_instance.crew().kickoff(inputs=inputs1)
                return str(expanded_idea)
            finally:
                crew_instance.stop()
        
        if langfuse:
            # Create business logic span for idea expansion
            with langfuse.start_as_current_span(name="idea_expansion") as span:
                try:
                    span.update(
                        metadata={
                            "step": "1_idea_expansion",
                            "idea_preview": str(idea)[:100],
                        }
                    )
                    result = _execute()
                    span.update(
                        metadata={
                            "completed": True,
                            "output_length": len(str(result)),
                        }
                    )
                    return result
                except Exception as span_error:
                    span.update(
                        metadata={
                            "completed": False,
                            "error": str(span_error),
                            "error_type": type(span_error).__name__,
                        }
                    )
                    print(f"[Langfuse] Idea expansion failed: {span_error}")
                    raise
        else:
            return _execute()

    def runChooseTemplateCrew(self, expanded_idea):
        """Execute template selection and return template name"""
        def _execute():
            crew_instance = TemplateSelectionCrew()
            try:
                inputs2 = {"idea": expanded_idea}
                with crew_instance.mcp_adapter as tools:
                    result = crew_instance.crew().kickoff(inputs=inputs2)
                    template_name = str(result).strip()
                    print(f"✅ Template selected: {template_name}")
                    return template_name
            finally:
                crew_instance.stop()
        
        if langfuse:
            # Create business logic span for template selection
            with langfuse.start_as_current_span(name="template_selection") as span:
                try:
                    span.update(
                        metadata={
                            "step": "2_template_selection",
                            "input_length": len(str(expanded_idea)),
                        }
                    )
                    template_name = _execute()
                    span.update(
                        metadata={
                            "completed": True,
                            "template_name": template_name,
                        }
                    )
                    return template_name
                except Exception as span_error:
                    span.update(
                        metadata={
                            "completed": False,
                            "error": str(span_error),
                            "error_type": type(span_error).__name__,
                        }
                    )
                    print(f"[Langfuse] Template selection failed: {span_error}")
                    raise
        else:
            return _execute()

    def runCreateContentCrew(self, expanded_idea, template_name):
        """Execute content creation for HTML landing page"""
        def _execute():
            crew_instance = ContentCreationCrew()
            try:
                # Calculate absolute paths
                root_dir = Path(__file__).parent.parent.parent
                template_path = str(root_dir / "src" / "templates" / template_name)
                output_path = str(root_dir / "tmp" / "workdir" / "landing_page.html")

                inputs3 = {
                    "expanded_idea": expanded_idea,
                    "template_path": template_path,
                    "output_path": output_path,
                }
                with crew_instance.mcp_adapter as tools:
                    crew_instance.crew().kickoff(inputs=inputs3)
                print("✅ Content generation completed")
            finally:
                crew_instance.stop()
        
        if langfuse:
            # Create business logic span for content creation
            with langfuse.start_as_current_span(name="content_creation") as span:
                try:
                    # Calculate absolute paths
                    root_dir = Path(__file__).parent.parent.parent
                    template_path = str(root_dir / "src" / "templates" / template_name)
                    output_path = str(root_dir / "tmp" / "workdir" / "landing_page.html")
                    
                    span.update(
                        metadata={
                            "step": "3_content_creation",
                            "template_name": template_name,
                            "template_path": template_path,
                            "output_path": output_path,
                        }
                    )
                    _execute()
                    span.update(
                        metadata={
                            "completed": True,
                            "output_file_exists": Path(output_path).exists(),
                        }
                    )
                except Exception as span_error:
                    span.update(
                        metadata={
                            "completed": False,
                            "error": str(span_error),
                            "error_type": type(span_error).__name__,
                        }
                    )
                    print(f"[Langfuse] Content creation failed: {span_error}")
                    raise
        else:
            _execute()


def save_session_info(
    inputs: Dict[str, Any],
    result: Dict[str, Any],
    execution_time: float,
    trace_id: Optional[str] = None,
    crew_retry_count: int = 0,
):
    """Save simplified session information to disk"""
    try:
        session_dir = Path(result.get("session_dir", "."))
        session_file = session_dir / "session_info.json"

        session_data = {
            "inputs": inputs,
            "result_status": result["status"],
            "timestamp": result["timestamp"],
            "execution_time_seconds": round(execution_time, 3),
            "html_file_generated": result.get("html_file", None),
            "session_directory": str(session_dir),
            "trace_id": trace_id if trace_id else "No trace ID available",
            "execution_metadata": {
                "success": result["status"] == "success",
                "error_message": (
                    result.get("error") if result["status"] == "error" else None
                ),
            },
            # Orchestrator level retry information
            "crew_retry_count": crew_retry_count,
            "crew_total_attempts": crew_retry_count + 1,
            "crew_retry_info": (
                "No crew retries needed"
                if crew_retry_count == 0
                else f"Crew succeeded after {crew_retry_count} retry(s)"
            ),
        }

        # Add validation results if available
        if "validation" in result and result["validation"]:
            session_data["validation"] = result["validation"]

        # Save main session information
        with open(session_file, "w", encoding="utf-8") as f:
            json.dump(session_data, f, indent=2, ensure_ascii=False)

        print(f"📋 Session information saved to: {session_file}")

    except Exception as e:
        print(f"⚠️ Error saving session information: {str(e)}")


def load_test_case(test_case_path: str) -> dict:
    """Load test case from JSON file"""
    try:
        with open(test_case_path, "r", encoding="utf-8") as f:
            test_case = json.load(f)

        # Validate required fields
        required_fields = ["name", "description", "idea"]
        for field in required_fields:
            if field not in test_case:
                raise ValueError(f"Missing required field: {field}")

        return test_case
    except Exception as e:
        raise ValueError(f"Error loading test case from {test_case_path}: {str(e)}")


def create_result_directory(test_case_name: str) -> Path:
    """Create a unique result directory for this test run"""
    # Create test_results directory if it doesn't exist
    root_dir = Path(__file__).parent.parent.parent
    results_dir = root_dir / "test_results"
    results_dir.mkdir(exist_ok=True)

    # Create timestamp-based subdirectory
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    test_name_clean = "".join(
        c for c in test_case_name if c.isalnum() or c in ("_", "-")
    ).rstrip()
    result_subdir = results_dir / f"{timestamp}_{test_name_clean}"
    result_subdir.mkdir(exist_ok=True)

    return result_subdir


def run_with_test_case(test_case_path: str):
    """Simplified test case runner for HTML landing page generation

    Args:
        test_case_path: Path to the test case JSON file
    """
    start_time = time.time()

    # Retry configuration for crew execution
    max_crew_retries = int(os.getenv("MAX_CREW_RETRIES", "2"))
    crew_retry_count = 0
    crew_result = None

    try:
        # Load test case
        print(f"📁 Loading test case from: {test_case_path}")
        test_case = load_test_case(test_case_path)

        print(f"🎯 Test Case: {test_case['name']}")
        print(f"📝 Description: {test_case['description']}")
        print(f"💡 Idea: {test_case['idea']}")

        # Create result directory
        result_dir = create_result_directory(test_case["name"])
        print(f"📂 Results will be saved to: {result_dir}")

        # Copy test case to result directory for reference
        shutil.copy2(test_case_path, result_dir / "test_case.json")
        idea = test_case["idea"]

        # Setup directories
        original_cwd = Path.cwd()
        root_dir = Path(__file__).parent.parent.parent
        tmp_dir = root_dir / "tmp"
        tmp_dir.mkdir(parents=True, exist_ok=True)

        # Create workdir inside tmp
        workdir = tmp_dir / "workdir"
        if not workdir.exists():
            workdir.mkdir(parents=True, exist_ok=True)

        # Change working directory to tmp
        os.chdir(tmp_dir)
        print(f"🔄 Changed working directory to: {tmp_dir}")

        try:
            print("🚀 Starting AI crew generation...")

            # Execute with Langfuse tracing and retry mechanism
            trace_id = None
            if langfuse:
                try:
                    # Use context manager to create named span
                    with langfuse.start_as_current_span(
                        name="landing_page_generation-MCP"
                    ) as span:
                        # Get trace ID for later retrieval
                        trace_id = span.trace_id
                        print(f"[Langfuse] Trace created with ID: {trace_id}")

                        # Add metadata
                        span.update(
                            metadata={
                                "idea": str(idea)[:100],
                                "max_crew_retries": max_crew_retries,
                            }
                        )

                        # Retry loop for crew execution
                        while crew_retry_count <= max_crew_retries and crew_result is None:
                            try:
                                # Create child span for each attempt with clear naming
                                retry_suffix = (
                                    f" (retry {crew_retry_count})" if crew_retry_count > 0 else ""
                                )
                                span_name = f"crew_execution{retry_suffix}"

                                with langfuse.start_as_current_span(
                                    name=span_name
                                ) as execution_span:
                                    print(
                                        f"[Crew] Starting execution attempt {crew_retry_count + 1}/{max_crew_retries + 1}"
                                    )

                                    # Create new crew instance for each attempt
                                    crew = LandingPageCrew(idea)
                                    crew.run()
                                    crew_result = True  # Mark as successful

                                    print(
                                        f"[Crew] Execution attempt {crew_retry_count + 1} succeeded"
                                    )

                            except Exception as crew_error:
                                crew_retry_count += 1
                                error_msg = str(crew_error)
                                print(
                                    f"[Crew] Execution attempt {crew_retry_count} failed: {error_msg}"
                                )

                                # Check if we should retry
                                if crew_retry_count <= max_crew_retries:
                                    print(
                                        f"[Crew] Retrying... (attempt {crew_retry_count + 1}/{max_crew_retries + 1})"
                                    )
                                    # Clean up workdir for retry
                                    workdir_path = tmp_dir / "workdir"
                                    if workdir_path.exists():
                                        try:
                                            shutil.rmtree(workdir_path)
                                            workdir_path.mkdir(parents=True, exist_ok=True)
                                        except Exception as cleanup_error:
                                            print(
                                                f"⚠️  Warning: Failed to cleanup workdir: {cleanup_error}"
                                            )
                                else:
                                    print(
                                        f"[Crew] Max retries ({max_crew_retries}) reached. Giving up."
                                    )
                                    raise crew_error

                        # Update completion status
                        span.update(
                            metadata={
                                "completed": True,
                                "crew_retry_count": crew_retry_count,
                                "crew_total_attempts": crew_retry_count + 1,
                            }
                        )
                except Exception as span_error:
                    print(f"[Langfuse] Failed to create main span: {span_error}")
                    # Don't execute fallback to avoid creating new traces
                    # The error will be handled by the outer exception handler
                    raise
            else:
                # No tracing available, execute with simple retry
                print("[Langfuse] Tracing not available, executing without trace")
                while crew_retry_count <= max_crew_retries and crew_result is None:
                    try:
                        print(
                            f"[Crew] Starting execution attempt {crew_retry_count + 1}/{max_crew_retries + 1}"
                        )
                        
                        # Create new crew instance for each attempt
                        crew = LandingPageCrew(idea)
                        crew.run()
                        crew_result = True  # Mark as successful
                        
                        print(
                            f"[Crew] Execution attempt {crew_retry_count + 1} succeeded"
                        )
                    except Exception as crew_error:
                        crew_retry_count += 1
                        error_msg = str(crew_error)
                        print(
                            f"[Crew] Execution attempt {crew_retry_count} failed: {error_msg}"
                        )
                        
                        if crew_retry_count <= max_crew_retries:
                            print(
                                f"[Crew] Retrying... (attempt {crew_retry_count + 1}/{max_crew_retries + 1})"
                            )
                            # Clean up workdir for retry
                            workdir_path = tmp_dir / "workdir"
                            if workdir_path.exists():
                                try:
                                    shutil.rmtree(workdir_path)
                                    workdir_path.mkdir(parents=True, exist_ok=True)
                                except Exception as cleanup_error:
                                    print(
                                        f"⚠️  Warning: Failed to cleanup workdir: {cleanup_error}"
                                    )
                        else:
                            print(
                                f"[Crew] Max retries ({max_crew_retries}) reached. Giving up."
                            )
                            raise crew_error

            # Flush trace data to Langfuse server with error handling
            if langfuse:
                try:
                    langfuse.flush()
                    print("[Langfuse] Trace data flushed successfully")
                except Exception as flush_error:
                    print(f"[Langfuse] Warning: Failed to flush trace: {flush_error}")

            # Validate and copy the generated HTML file
            html_source = workdir / "landing_page.html"
            validation_results = None

            if html_source.exists():
                # Run HTML validation
                print("\n🔍 Validating generated HTML...")

                # Try to find the original template for structure comparison
                template_path = None
                template_files = list(
                    (root_dir / "src" / "templates").glob("*-template.html")
                )
                if template_files:
                    # Use first template as reference, or try to detect which was used
                    template_path = template_files[0]  # Default to first template

                validation_results = validate_html_file(html_source, template_path)

                # Print validation report
                report = generate_validation_report(validation_results)
                print("\n" + report)

                # Save validation results
                validation_file = result_dir / "html_validation.json"
                with open(validation_file, "w", encoding="utf-8") as f:
                    json.dump(validation_results, f, indent=2, ensure_ascii=False)
                print(f"📊 Validation results saved to: {validation_file}")

                # Copy HTML to result directory
                html_dest = result_dir / f"{test_case['name']}_landing_page.html"
                shutil.copy2(html_source, html_dest)
                print(f"📄 Generated HTML saved to: {html_dest}")
            else:
                print("❌ ERROR: landing_page.html not found in workdir")
                print("   → The LLM did not generate the HTML file")
                print(
                    "   → This usually means the agent failed to call write_file_with_content tool"
                )
                html_dest = None

                # Import the function to create no-HTML report
                from tools.html_validator import create_no_html_validation_report

                # Create comprehensive 0-score validation report
                validation_results = create_no_html_validation_report(
                    reason="LLM agent did not call write_file_with_content tool"
                )

                # Save the validation report
                validation_file = result_dir / "html_validation.json"
                with open(validation_file, "w", encoding="utf-8") as f:
                    json.dump(validation_results, f, indent=2, ensure_ascii=False)
                print(f"📊 Validation report (0 score) saved to: {validation_file}")

                # Print summary
                print("\n" + "=" * 70)
                print("📋 VALIDATION SUMMARY - NO HTML GENERATED")
                print("=" * 70)
                print(
                    f"Score: {validation_results['score']}/100 ({validation_results['grade']})"
                )
                print(f"Status: {validation_results['performance_level']}")
                print("\n⚠️  WARNINGS:")
                for warning in validation_results["warnings"]:
                    print(f"  • {warning}")
                print("\n💡 RECOMMENDATIONS:")
                for rec in validation_results["recommendations"][:5]:
                    print(f"  • {rec}")
                print("=" * 70 + "\n")

            # Clean up workdir
            try:
                if workdir.exists():
                    shutil.rmtree(workdir)
                    print(f"🗑️  Successfully cleaned up temporary directory: {workdir}")
            except Exception as e:
                print(f"⚠️  Error when deleting workdir: {e}")

            # Calculate execution time
            execution_time = time.time() - start_time

            # Retrieve and save Langfuse trace data with retry mechanism
            if trace_id:
                max_retries = 5
                retry_delay = 2  # seconds
                trace_saved = False

                for attempt in range(max_retries):
                    try:
                        print(
                            f"[Langfuse] Attempting to retrieve trace: {trace_id} (attempt {attempt + 1}/{max_retries})"
                        )

                        # Use get_client() to get authenticated client
                        langfuse_client = get_client()
                        trace = langfuse_client.api.trace.get(trace_id)

                        if trace:
                            # Save trace data to JSON file
                            trace_file_path = result_dir / "langfuse_trace.json"
                            with open(trace_file_path, "w", encoding="utf-8") as f:
                                json.dump(
                                    trace.dict() if hasattr(trace, "dict") else trace,
                                    f,
                                    indent=2,
                                    ensure_ascii=False,
                                    default=str,
                                )
                            print(f"[Langfuse] Trace saved successfully: {trace_id}")
                            trace_saved = True
                            break
                        else:
                            print(
                                f"[Langfuse] Trace returned None (attempt {attempt + 1}/{max_retries})"
                            )
                            if attempt < max_retries - 1:
                                print(
                                    f"[Langfuse] Waiting {retry_delay} seconds before retry..."
                                )
                                time.sleep(retry_delay)

                    except Exception as e:
                        error_type = type(e).__name__
                        error_msg = str(e)
                        print(
                            f"[Langfuse] Error retrieving trace (attempt {attempt + 1}/{max_retries}): {error_type}: {error_msg}"
                        )

                        # Check if this is a "not found" error
                        if (
                            "NotFoundError" in error_type
                            or "not found" in error_msg.lower()
                        ):
                            if attempt < max_retries - 1:
                                print(
                                    f"[Langfuse] Trace not yet available, waiting {retry_delay} seconds before retry..."
                                )
                                time.sleep(retry_delay)
                                continue
                            else:
                                # Last attempt failed - save detailed error
                                error_file_path = (
                                    result_dir / "langfuse_trace_error.txt"
                                )
                                with open(error_file_path, "w", encoding="utf-8") as f:
                                    f.write(f"Trace ID: {trace_id}\n")
                                    f.write(f"Max retries attempted: {max_retries}\n")
                                    f.write(f"Final error type: {error_type}\n")
                                    f.write(f"Final error message: {error_msg}\n")
                                    f.write(
                                        f"Timestamp: {datetime.now().isoformat()}\n"
                                    )
                                    f.write(
                                        f"Possible cause: Trace not yet propagated to Langfuse backend\n"
                                    )
                                    f.write(
                                        f"Recommendation: Check Langfuse service status and configuration\n"
                                    )
                                print(
                                    f"[Langfuse] Failed to retrieve trace after {max_retries} attempts"
                                )
                                print(
                                    f"[Langfuse] Error details saved to: {error_file_path}"
                                )
                        else:
                            # Other error types - save and continue
                            if attempt == max_retries - 1:
                                error_file_path = (
                                    result_dir / "langfuse_trace_error.txt"
                                )
                                with open(error_file_path, "w", encoding="utf-8") as f:
                                    f.write(f"Trace ID: {trace_id}\n")
                                    f.write(f"Error type: {error_type}\n")
                                    f.write(f"Error message: {error_msg}\n")
                                    f.write(
                                        f"Timestamp: {datetime.now().isoformat()}\n"
                                    )
                                print(
                                    f"[Langfuse] Unexpected error, details saved to: {error_file_path}"
                                )

                if not trace_saved:
                    print(
                        f"[Langfuse] Could not save trace data after {max_retries} attempts"
                    )
            else:
                # No trace ID available
                print(
                    "[Langfuse] No trace ID available - execution completed without tracing"
                )
                no_trace_file_path = result_dir / "no_trace_info.txt"
                with open(no_trace_file_path, "w", encoding="utf-8") as f:
                    f.write("No trace ID was generated during execution.\n")
                    f.write("Possible reasons:\n")
                    f.write("1. Langfuse span creation failed\n")
                    f.write("2. Environment variables not properly set\n")
                    f.write("3. Langfuse service unavailable\n")
                    f.write(f"Timestamp: {datetime.now().isoformat()}\n")
                print(f"[Langfuse] No trace info saved to: {no_trace_file_path}")

            # Prepare result data for session info
            result_data = {
                "status": "success",
                "timestamp": datetime.now().isoformat(),
                "session_dir": str(result_dir),
                "html_file": str(html_dest) if html_dest else None,
                "validation": (
                    {
                        "passed": (
                            validation_results.get("score", 0) >= 70
                            if validation_results
                            else False
                        ),
                        "score": (
                            validation_results.get("score", 0)
                            if validation_results
                            else 0
                        ),
                        "grade": (
                            validation_results.get("grade", "F")
                            if validation_results
                            else "F"
                        ),
                    }
                    if validation_results
                    else None
                ),
            }

            # Save execution info
            save_session_info(test_case, result_data, execution_time, trace_id, crew_retry_count)

            print("\n" + "=" * 50)
            print("✅ GENERATION COMPLETED SUCCESSFULLY!")
            print("=" * 50)
            print(f"🎯 Test Case: {test_case['name']}")
            print(f"⏱️  Execution Time: {execution_time:.1f} seconds")
            if validation_results:
                print(
                    f"📊 Validation Score: {validation_results['score']}/100 (Grade: {validation_results['grade']})"
                )
            print(f"📄 Generated HTML: {html_dest}")
            print(f"📂 All Results: {result_dir}")

        finally:
            # Always change back to original directory
            os.chdir(original_cwd)

    except Exception as e:
        execution_time = time.time() - start_time
        error_msg = str(e)

        print(f"\n❌ Error during generation: {error_msg}")

        # Try to save error info
        try:
            result_dir = create_result_directory(f"failed_{Path(test_case_path).stem}")
            shutil.copy2(test_case_path, result_dir / "test_case.json")
            test_case = load_test_case(test_case_path)

            # Prepare error result data
            error_result_data = {
                "status": "error",
                "error": error_msg,
                "timestamp": datetime.now().isoformat(),
                "session_dir": str(result_dir),
            }

            # Save error session info (no trace_id available in error case)
            save_session_info(test_case, error_result_data, execution_time, None, crew_retry_count)

            print(f"📂 Error details saved to: {result_dir}")

        except Exception as save_error:
            print(f"⚠️  Could not save error information: {str(save_error)}")

        # Re-raise the exception
        raise


def list_test_cases():
    """List all available test cases"""
    root_dir = Path(__file__).parent.parent.parent
    test_cases_dir = root_dir / "test_cases"

    if not test_cases_dir.exists():
        print("No test_cases directory found")
        return []

    test_files = sorted(test_cases_dir.glob("*.json"))

    print("\nAvailable test cases:")
    print("=" * 50)
    for idx, test_file in enumerate(test_files, 1):
        try:
            with open(test_file, "r") as f:
                data = json.load(f)
            print(f"{idx}. {test_file.name}")
            print(f"   Name: {data.get('name', 'N/A')}")
            print(f"   Description: {data.get('description', 'N/A')}")
            print()
        except:
            print(f"{idx}. {test_file.name} (Could not read)")

    return test_files


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="Run simplified HTML landing page generator"
    )
    parser.add_argument(
        "-t",
        "--test-case",
        type=str,
        help="Test case JSON file name (from test_cases directory)",
    )
    parser.add_argument(
        "-l",
        "--list-test-cases",
        action="store_true",
        help="List all available test cases",
    )

    args = parser.parse_args()

    if args.list_test_cases:
        list_test_cases()
        return 0

    if not args.test_case:
        print("Error: Please specify a test case with -t or --test-case")
        print("Use -l or --list-test-cases to see available test cases")
        return 1

    # Find test case file
    root_dir = Path(__file__).parent.parent.parent
    test_cases_dir = root_dir / "test_cases"
    test_case_path = test_cases_dir / args.test_case

    if not test_case_path.exists():
        print(f"Error: Test case file not found: {test_case_path}")
        return 1

    # Run the test case
    try:
        run_with_test_case(str(test_case_path))
        return 0
    except Exception as e:
        print(f"\nFatal error: {str(e)}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
