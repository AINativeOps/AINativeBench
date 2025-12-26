"""A2A Orchestrator for Landing Page Generation

This orchestrator coordinates the three A2A servers to execute the complete
landing page generation workflow: idea expansion → template selection → content creation.
"""

import argparse
import asyncio
import json
import os
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional
from uuid import uuid4

import httpx
from dotenv import load_dotenv
from langfuse import Langfuse, get_client
from openinference.instrumentation.crewai import CrewAIInstrumentor
from openinference.instrumentation.litellm import LiteLLMInstrumentor
from opentelemetry.propagate import inject

# Add parent directories to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.tools.html_validator import (
    validate_html_file,
    generate_validation_report,
    create_no_html_validation_report,
)

# Load environment variables (reload to get latest values from A2A servers)
load_dotenv(override=True)

# A2A Server URLs (read from environment)
import logging

IDEA_EXPANSION_URL = os.getenv("IDEA_EXPANSION_SERVER_URL", "http://localhost:10001")
TEMPLATE_SELECTION_URL = os.getenv(
    "TEMPLATE_SELECTION_SERVER_URL", "http://localhost:10002"
)
CONTENT_CREATION_URL = os.getenv(
    "CONTENT_CREATION_SERVER_URL", "http://localhost:10003"
)

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Log configuration
logger.info(f"A2A Server Configuration:")
logger.info(f"  Idea Expansion: {IDEA_EXPANSION_URL}")
logger.info(f"  Template Selection: {TEMPLATE_SELECTION_URL}")
logger.info(f"  Content Creation: {CONTENT_CREATION_URL}")

# Initialize Langfuse client
try:
    langfuse = Langfuse(
        secret_key=os.environ.get("LANGFUSE_SECRET_KEY"),
        public_key=os.environ.get("LANGFUSE_PUBLIC_KEY"),
        host=os.environ.get("LANGFUSE_HOST", "http://localhost:3000"),
    )
    CrewAIInstrumentor().instrument(skip_dep_check=True)
    LiteLLMInstrumentor().instrument()
    logger.info("[Langfuse] Client initialized successfully")
except Exception as e:
    logger.warning(f"[Langfuse] Failed to initialize: {e}")
    langfuse = None


class LandingPageOrchestrator:
    """Orchestrates the Landing Page Generation workflow using A2A protocol servers."""

    def __init__(self, test_case_name: str):
        """Initialize the orchestrator.

        Args:
            test_case_name: Name of the test case to run
        """
        self.test_case_name = test_case_name
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.run_id = f"run_{self.session_id}"
        self.start_time = datetime.now().isoformat()

        # Tracing
        self.trace_id: Optional[str] = None

        # Retry configuration
        self.max_crew_retries = int(os.getenv("MAX_CREW_RETRIES", "2"))
        self.crew_retry_count = 0

        # Workflow data
        self.idea: str = ""
        self.expanded_idea: str = ""
        self.template_name: str = ""

        # HTTP client for A2A communication
        self.client = httpx.AsyncClient(
            timeout=None
        )  # No timeout for A2A communication

        # Get absolute project root path
        self.project_root = Path.cwd().absolute()

        logger.info(f"\n{'='*60}")
        logger.info(f"Landing Page Orchestrator - Test Case: {test_case_name}")
        logger.info(f"Run ID: {self.run_id}")
        logger.info(f"{'='*60}\n")

    async def call_a2a_agent(self, url: str, payload: dict, agent_name: str) -> dict:
        """Call an A2A agent via HTTP using JSONRPC protocol.

        Args:
            url: Agent server URL
            payload: Request payload
            agent_name: Name for logging

        Returns:
            Parsed response data
        """
        logger.info(f"Calling {agent_name}...")

        # Create a span for this A2A call if tracing is enabled
        async def _execute_call():
            # Format as JSONRPC request
            request_id = str(uuid4())
            a2a_request = {
                "jsonrpc": "2.0",
                "id": request_id,
                "method": "message/send",
                "params": {
                    "message": {
                        "role": "user",
                        "parts": [
                            {
                                "kind": "text",
                                "text": json.dumps(payload, ensure_ascii=False),
                            }
                        ],
                        "messageId": uuid4().hex,
                    }
                },
            }

            # Propagate trace context to A2A server
            headers = {"Content-Type": "application/json"}
            if langfuse:
                inject(headers)
                if "traceparent" in headers:
                    logger.debug(
                        f"[Trace] Propagating trace context to {agent_name}: {headers['traceparent'][:50]}..."
                    )
                else:
                    logger.warning(
                        f"[Trace] No traceparent header to propagate to {agent_name}!"
                    )

            # POST to server root path
            response = await self.client.post(url, json=a2a_request, headers=headers)
            response.raise_for_status()
            return response

        try:
            # Execute with tracing span
            if langfuse:
                with langfuse.start_as_current_span(
                    name=f"a2a_call_{agent_name.lower().replace(' ', '_')}"
                ) as span:
                    try:
                        span.update(
                            metadata={
                                "url": url,
                                "agent_name": agent_name,
                                "payload_keys": list(payload.keys()),
                            }
                        )

                        response = await _execute_call()

                        span.update(
                            metadata={
                                "http_status": response.status_code,
                                "completed": True,
                            }
                        )
                    except Exception as span_error:
                        span.update(
                            metadata={
                                "error": str(span_error),
                                "error_type": type(span_error).__name__,
                                "completed": False,
                            }
                        )
                        raise
            else:
                response = await _execute_call()

            # Parse JSONRPC response
            result = response.json()
            logger.debug(f"Raw response from {agent_name}: {result}")

            # Extract result from JSONRPC response
            if "result" in result:
                message_result = result["result"]
                result_kind = message_result.get(
                    "kind", message_result.get("type", "unknown")
                )

                # Handle message type response
                if result_kind == "message":
                    parts = message_result.get("parts", [])
                    if parts:
                        first_part = parts[0]
                        text_content = first_part.get("text", "")
                        data = json.loads(text_content)

                        logger.info(f"✅ {agent_name} completed successfully")
                        return data

                # Handle task type response (with artifacts)
                elif result_kind in ("task", "taskResult"):
                    artifacts = message_result.get("artifacts", [])
                    if artifacts:
                        artifact_parts = artifacts[0].get("parts", [])
                        if artifact_parts:
                            text_content = artifact_parts[0].get("text", "")
                            data = json.loads(text_content)

                            logger.info(f"✅ {agent_name} completed successfully")
                            return data

            logger.error(
                f"Could not extract data from response. Result kind: {result.get('result', {}).get('kind', 'N/A')}"
            )
            logger.error(f"Full response structure: {json.dumps(result, indent=2)}")
            raise ValueError(
                f"Unexpected response format from {agent_name}: result_kind={result.get('result', {}).get('kind', 'unknown')}"
            )

        except Exception as e:
            logger.error(f"❌ Error calling {agent_name}: {e}")
            raise

    async def expand_idea(self):
        """Step 1: Expand the initial idea."""
        logger.info(f"\n💡 Step 1: Expanding Idea")
        logger.info(f"Idea: {self.idea[:100]}...")

        async def _execute():
            payload = {"idea": self.idea}

            result = await self.call_a2a_agent(
                IDEA_EXPANSION_URL, payload, "Idea Expansion"
            )

            # Extract expanded idea
            self.expanded_idea = result.get("expanded_idea", str(result))

            logger.info(f"✅ Idea expanded: {len(self.expanded_idea)} characters")

        if langfuse:
            with langfuse.start_as_current_span(name="expand_idea") as span:
                try:
                    await _execute()
                    span.update(
                        metadata={
                            "expanded_length": len(self.expanded_idea),
                            "completed": True,
                        }
                    )
                except Exception as exec_error:
                    span.update(
                        metadata={
                            "error": str(exec_error),
                            "error_type": type(exec_error).__name__,
                            "completed": False,
                        }
                    )
                    raise
        else:
            await _execute()

    async def select_template(self):
        """Step 2: Select appropriate template."""
        logger.info(f"\n🎨 Step 2: Selecting Template")

        async def _execute():
            payload = {"expanded_idea": self.expanded_idea}

            result = await self.call_a2a_agent(
                TEMPLATE_SELECTION_URL, payload, "Template Selection"
            )

            # Extract template name
            self.template_name = result.get("template_name", str(result)).strip()

            logger.info(f"✅ Template selected: {self.template_name}")

        if langfuse:
            with langfuse.start_as_current_span(name="select_template") as span:
                try:
                    await _execute()
                    span.update(
                        metadata={
                            "template_name": self.template_name,
                            "completed": True,
                        }
                    )
                except Exception as exec_error:
                    span.update(
                        metadata={
                            "error": str(exec_error),
                            "error_type": type(exec_error).__name__,
                            "completed": False,
                        }
                    )
                    raise
        else:
            await _execute()

    async def create_content(self, template_path: str, output_path: str):
        """Step 3: Create HTML content."""
        logger.info(f"\n✍️  Step 3: Creating HTML Content")

        async def _execute():
            payload = {
                "expanded_idea": self.expanded_idea,
                "template_path": template_path,
                "output_path": output_path,
            }

            result = await self.call_a2a_agent(
                CONTENT_CREATION_URL, payload, "Content Creation"
            )

            # Check result
            success = result.get("success", False)
            output_exists = Path(output_path).exists()

            logger.info(
                f"✅ Content creation completed (Success: {success}, File exists: {output_exists})"
            )

        if langfuse:
            with langfuse.start_as_current_span(name="create_content") as span:
                try:
                    await _execute()
                    span.update(
                        metadata={"output_path": output_path, "completed": True}
                    )
                except Exception as exec_error:
                    span.update(
                        metadata={
                            "error": str(exec_error),
                            "error_type": type(exec_error).__name__,
                            "completed": False,
                        }
                    )
                    raise
        else:
            await _execute()

    async def _run_workflow(self, template_path: str, output_path: str):
        """Internal workflow execution (wrapped by tracing)."""
        # Step 1: Expand idea
        await self.expand_idea()

        # Step 2: Select template
        await self.select_template()

        # Step 3: Create content
        await self.create_content(template_path, output_path)

        logger.info("✅ Landing page generation workflow completed successfully!")

    async def _retrieve_and_save_trace(self, result_dir: Path):
        """Retrieve and save trace data from Langfuse backend."""
        if not self.trace_id:
            return

        # Wait for remote spans to be flushed to backend
        logger.info("[Langfuse] Waiting for remote spans to be flushed...")
        await asyncio.sleep(15)

        # Retry mechanism for trace retrieval
        max_retries = 5
        retry_delay = 3

        for attempt in range(max_retries):
            try:
                logger.info(
                    f"[Langfuse] Retrieving trace (attempt {attempt + 1}/{max_retries})..."
                )

                langfuse_client = get_client()
                trace = langfuse_client.api.trace.get(self.trace_id)

                if trace:
                    # Save to JSON file
                    trace_file = result_dir / "langfuse_trace.json"
                    with open(trace_file, "w", encoding="utf-8") as f:
                        json.dump(
                            trace.dict() if hasattr(trace, "dict") else trace,
                            f,
                            indent=2,
                            ensure_ascii=False,
                            default=str,
                        )
                    logger.info(f"[Langfuse] ✅ Trace saved to: {trace_file}")
                    logger.info(f"[Langfuse] Trace ID: {self.trace_id}")
                    return

            except Exception as e:
                if "not found" in str(e).lower() and attempt < max_retries - 1:
                    logger.warning(
                        f"[Langfuse] Trace not ready yet, waiting {retry_delay}s..."
                    )
                    await asyncio.sleep(retry_delay)
                else:
                    logger.error(f"[Langfuse] Error retrieving trace: {e}")

        logger.warning(
            f"[Langfuse] Failed to retrieve trace after {max_retries} attempts"
        )

    async def run(
        self, idea: str, result_dir: Path, template_path: str, output_path: str
    ):
        """Execute the complete landing page generation workflow.

        Args:
            idea: Initial idea for landing page
            result_dir: Directory to save results
            template_path: Path to template directory
            output_path: Path to output HTML file
        """
        self.idea = idea

        workflow_result = None

        try:
            # Execute workflow with tracing and retry
            if langfuse:
                try:
                    with langfuse.start_as_current_span(
                        name="landing_page_generation-A2A_mix"
                    ) as span:
                        # Store trace ID for later retrieval
                        self.trace_id = span.trace_id

                        # Add metadata
                        span.update(
                            metadata={
                                "session_id": self.session_id,
                                "run_id": self.run_id,
                                "idea": idea[:100],
                                "max_crew_retries": self.max_crew_retries,
                            }
                        )

                        logger.info(f"[Langfuse] 🔍 Trace ID: {self.trace_id}")

                        # Retry loop for crew execution
                        while (
                            self.crew_retry_count <= self.max_crew_retries
                            and workflow_result is None
                        ):
                            try:
                                # Create sub-span for each attempt
                                retry_suffix = (
                                    f" (retry {self.crew_retry_count})"
                                    if self.crew_retry_count > 0
                                    else ""
                                )
                                span_name = f"crew_execution{retry_suffix}"

                                with langfuse.start_as_current_span(
                                    name=span_name
                                ) as execution_span:
                                    logger.info(
                                        f"[Crew] Starting execution attempt {self.crew_retry_count + 1}/{self.max_crew_retries + 1}"
                                    )

                                    # Execute workflow
                                    await self._run_workflow(template_path, output_path)
                                    workflow_result = True  # Mark as successful

                                    logger.info(
                                        f"[Crew] Execution attempt {self.crew_retry_count + 1} succeeded"
                                    )

                            except Exception as crew_error:
                                self.crew_retry_count += 1
                                error_msg = str(crew_error)
                                logger.error(
                                    f"[Crew] Execution attempt {self.crew_retry_count} failed: {error_msg}"
                                )

                                # Check if we should retry
                                if self.crew_retry_count <= self.max_crew_retries:
                                    logger.info(
                                        f"[Crew] Retrying... (attempt {self.crew_retry_count + 1}/{self.max_crew_retries + 1})"
                                    )
                                    # Reset state for retry
                                    self.expanded_idea = ""
                                    self.template_name = ""
                                else:
                                    logger.error(
                                        f"[Crew] Max retries ({self.max_crew_retries}) reached. Giving up."
                                    )
                                    raise crew_error

                        # Update completion status
                        span.update(
                            metadata={
                                "completed": True,
                                "crew_retry_count": self.crew_retry_count,
                                "crew_total_attempts": self.crew_retry_count + 1,
                                "template_name": self.template_name,
                            }
                        )
                except Exception as span_error:
                    logger.error(f"[Langfuse] Failed to create main span: {span_error}")
                    raise
            else:
                # No tracing available, execute with simple retry
                while (
                    self.crew_retry_count <= self.max_crew_retries
                    and workflow_result is None
                ):
                    try:
                        logger.info(
                            f"[Crew] Starting execution attempt {self.crew_retry_count + 1}/{self.max_crew_retries + 1}"
                        )
                        await self._run_workflow(template_path, output_path)
                        workflow_result = True
                        logger.info(
                            f"[Crew] Execution attempt {self.crew_retry_count + 1} succeeded"
                        )
                    except Exception as crew_error:
                        self.crew_retry_count += 1
                        logger.error(
                            f"[Crew] Execution attempt {self.crew_retry_count} failed: {str(crew_error)}"
                        )
                        if self.crew_retry_count <= self.max_crew_retries:
                            logger.info(
                                f"[Crew] Retrying... (attempt {self.crew_retry_count + 1}/{self.max_crew_retries + 1})"
                            )
                            self.expanded_idea = ""
                            self.template_name = ""
                        else:
                            raise crew_error

        except Exception as e:
            logger.error(f"❌ Workflow failed: {e}", exc_info=True)
            raise

        finally:
            # Flush Langfuse data
            if langfuse:
                try:
                    logger.info("[Langfuse] Flushing trace data...")
                    langfuse.flush()
                    await asyncio.sleep(1.0)  # Wait for async operations
                    logger.debug("[Langfuse] Trace data flushed successfully")
                except Exception as flush_error:
                    logger.warning(f"[Langfuse] Failed to flush trace: {flush_error}")

            # Retrieve and save trace data
            if self.trace_id:
                await self._retrieve_and_save_trace(result_dir)

            await self.client.aclose()


def load_test_case(test_case_file: str) -> dict:
    """Load test case from JSON file."""
    test_case_path = Path("test_cases") / test_case_file

    if not test_case_path.exists():
        raise FileNotFoundError(f"Test case not found: {test_case_path}")

    with open(test_case_path, "r", encoding="utf-8") as f:
        test_case = json.load(f)

    # Validate required fields
    required_fields = ["name", "description", "idea"]
    for field in required_fields:
        if field not in test_case:
            raise ValueError(f"Test case missing required field: {field}")

    return test_case


def create_result_directory(test_case_name: str) -> Path:
    """Create a unique result directory for this test run."""
    root_dir = Path.cwd()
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


def save_session_info(
    test_case: Dict[str, Any],
    result: Dict[str, Any],
    execution_time: float,
    trace_id: Optional[str] = None,
):
    """Save session information to disk."""
    try:
        session_dir = Path(result.get("session_dir", "."))
        session_file = session_dir / "session_info.json"

        session_data = {
            "inputs": test_case,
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
        }

        # Add validation results if available
        if "validation" in result and result["validation"]:
            session_data["validation"] = result["validation"]

        # Save session information
        with open(session_file, "w", encoding="utf-8") as f:
            json.dump(session_data, f, indent=2, ensure_ascii=False)

        logger.info(f"📋 Session information saved to: {session_file}")

    except Exception as e:
        logger.error(f"⚠️ Error saving session information: {str(e)}")


async def main_async(test_case_file: str):
    """Main async entry point."""
    start_time = time.time()

    logger.info(f"Loading test case: {test_case_file}")
    test_case = load_test_case(test_case_file)

    logger.info(f"Starting Landing Page Generation Workflow")
    logger.info(f"Name: {test_case['name']}")
    logger.info(f"Description: {test_case['description']}")
    logger.info(f"Idea: {test_case['idea'][:100]}...")

    # Create result directory
    result_dir = create_result_directory(test_case["name"])
    logger.info(f"📂 Results will be saved to: {result_dir}")

    # Copy test case to result directory
    shutil.copy2(Path("test_cases") / test_case_file, result_dir / "test_case.json")

    # Setup temporary working directory
    root_dir = Path.cwd()
    tmp_dir = root_dir / "tmp"
    workdir = tmp_dir / "workdir"
    workdir.mkdir(parents=True, exist_ok=True)

    # Define paths
    template_path = str(root_dir / "src" / "templates")
    output_path = str(workdir / "landing_page.html")

    try:
        # Create orchestrator
        orchestrator = LandingPageOrchestrator(Path(test_case_file).stem)

        # Run workflow
        await orchestrator.run(
            test_case["idea"], result_dir, template_path, output_path
        )

        # Validate and copy HTML
        html_source = Path(output_path)
        validation_results = None

        if html_source.exists():
            logger.info("\n🔍 Validating generated HTML...")

            # Find template for comparison
            template_files = list(
                (root_dir / "src" / "templates").glob("*-template.html")
            )
            template_ref = template_files[0] if template_files else None

            validation_results = validate_html_file(html_source, template_ref)

            # Print validation report
            report = generate_validation_report(validation_results)
            logger.info("\n" + report)

            # Save validation results
            validation_file = result_dir / "html_validation.json"
            with open(validation_file, "w", encoding="utf-8") as f:
                json.dump(validation_results, f, indent=2, ensure_ascii=False)
            logger.info(f"📊 Validation results saved to: {validation_file}")

            # Copy HTML to result directory
            html_dest = result_dir / f"{test_case['name']}_landing_page.html"
            shutil.copy2(html_source, html_dest)
            logger.info(f"📄 Generated HTML saved to: {html_dest}")
        else:
            logger.error("❌ ERROR: landing_page.html not found")
            html_dest = None

            validation_results = create_no_html_validation_report(
                reason="LLM agent did not call write_file_with_content tool"
            )

            validation_file = result_dir / "html_validation.json"
            with open(validation_file, "w", encoding="utf-8") as f:
                json.dump(validation_results, f, indent=2, ensure_ascii=False)
            logger.info(f"📊 Validation report (0 score) saved to: {validation_file}")

        # Clean up workdir
        if workdir.exists():
            shutil.rmtree(workdir)

        # Calculate execution time
        execution_time = time.time() - start_time

        # Prepare result data
        result_data = {
            "status": "success",
            "timestamp": datetime.now().isoformat(),
            "session_dir": str(result_dir),
            "html_file": str(html_dest) if html_dest else None,
            "validation": (
                {
                    "passed": validation_results.get("score", 0) >= 70,
                    "score": validation_results.get("score", 0),
                    "grade": validation_results.get("grade", "F"),
                }
                if validation_results
                else None
            ),
        }

        # Save session info
        save_session_info(test_case, result_data, execution_time, orchestrator.trace_id)

        logger.info("\n" + "=" * 60)
        logger.info("✅ GENERATION COMPLETED SUCCESSFULLY!")
        logger.info("=" * 60)
        logger.info(f"🎯 Test Case: {test_case['name']}")
        logger.info(f"⏱️  Execution Time: {execution_time:.1f} seconds")
        if validation_results:
            logger.info(
                f"📊 Validation Score: {validation_results['score']}/100 (Grade: {validation_results['grade']})"
            )
        logger.info(f"📄 Generated HTML: {html_dest}")
        logger.info(f"📂 All Results: {result_dir}")

    except Exception as e:
        execution_time = time.time() - start_time
        logger.error(f"\n❌ Error during generation: {e}", exc_info=True)

        # Save error info
        error_result_data = {
            "status": "error",
            "error": str(e),
            "timestamp": datetime.now().isoformat(),
            "session_dir": str(result_dir),
        }

        save_session_info(test_case, error_result_data, execution_time, None)
        raise


def main(argv: list[str] | None = None):
    """Main entry point for the orchestrator."""
    parser = argparse.ArgumentParser(
        description="Landing Page Generator Orchestrator - Coordinates A2A agents"
    )
    parser.add_argument(
        "test_case",
        type=str,
        help="Test case name (e.g., '001_wireless_earbuds_pro' for 001_wireless_earbuds_pro.json)",
    )

    args = parser.parse_args(argv)

    # Add .json extension if not present
    test_case_file = args.test_case
    if not test_case_file.endswith(".json"):
        test_case_file += ".json"

    # Run async workflow
    asyncio.run(main_async(test_case_file))


if __name__ == "__main__":
    main()
