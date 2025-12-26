"""Orchestrator for Recruitment Platform

Coordinates the three A2A Agent Servers via HTTP to execute the complete recruitment workflow.
"""

import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
import os
import logging
from uuid import uuid4
from typing import Dict, Any, Optional

import httpx

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from shared.types import RecruitmentMetadata
from test_cases.test_case_loader import TestCaseLoader

# Langfuse Tracing imports
from langfuse import Langfuse, get_client
from openinference.instrumentation.crewai import CrewAIInstrumentor
from openinference.instrumentation.litellm import LiteLLMInstrumentor
from opentelemetry.propagate import inject

# Load environment variables
load_dotenv(override=True)

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Initialize Langfuse client
try:
    langfuse = Langfuse(
        secret_key=os.environ.get("LANGFUSE_SECRET_KEY"),
        public_key=os.environ.get("LANGFUSE_PUBLIC_KEY"),
        host=os.environ.get("LANGFUSE_HOST", "http://localhost:3001"),
    )
    # Enable auto-instrumentation for CrewAI and LiteLLM
    CrewAIInstrumentor().instrument(skip_dep_check=True)
    LiteLLMInstrumentor().instrument()
    logger.info("[Langfuse] Client initialized successfully with instrumentation")
except Exception as e:
    logger.warning(f"[Langfuse] Failed to initialize: {e}")
    langfuse = None

# A2A Server URLs
JOB_ANALYSIS_SERVER_URL = os.environ.get(
    "JOB_ANALYSIS_SERVER_URL", "http://localhost:10001"
)
CANDIDATE_EVALUATION_SERVER_URL = os.environ.get(
    "CANDIDATE_EVALUATION_SERVER_URL", "http://localhost:10002"
)
INTERVIEW_COMMUNICATION_SERVER_URL = os.environ.get(
    "INTERVIEW_COMMUNICATION_SERVER_URL", "http://localhost:10003"
)


class RecruitmentOrchestrator:
    """Orchestrates the Recruitment workflow via A2A Server communication."""

    def __init__(self, test_case_name: str):
        """Initialize the orchestrator."""
        self.test_case_name = test_case_name
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.run_id = f"run_{self.session_id}"
        self.start_time = datetime.now().isoformat()

        # HTTP client for A2A communication
        self.http_client: Optional[httpx.AsyncClient] = None

        # Tracing
        self.trace_id = None

        # Retry configuration
        self.max_crew_retries = int(os.getenv("MAX_CREW_RETRIES", "2"))
        self.crew_retry_count = 0
        self.workflow_result = None

        # Recruitment data
        self.job_data: dict = {}
        self.job_analysis_result: str = ""
        self.candidate_evaluation_result: str = ""
        self.interview_communication_result: str = ""

        # Project root path
        self.project_root = Path.cwd().absolute()

        # Initialize test case loader
        self.test_case_loader = TestCaseLoader(self.project_root / "test_cases")

        logger.info(f"\n{'='*60}")
        logger.info(f"Recruitment Orchestrator (A2A) - Test Case: {test_case_name}")
        logger.info(f"Run ID: {self.run_id}")
        logger.info(f"{'='*60}\n")

    def _reset_state(self):
        """Reset workflow state before retry."""
        self.workflow_result = None
        self.job_analysis_result = ""
        self.candidate_evaluation_result = ""
        self.interview_communication_result = ""

    async def _call_a2a_server(
        self, server_url: str, data: Dict[str, Any]
    ) -> tuple[Optional[dict], Optional[int]]:
        """Call an A2A server via JSONRPC 2.0 protocol

        Args:
            server_url: URL of the A2A server
            data: Business data to send (will be JSON-serialized)

        Returns:
            Tuple of (result dict from server or None, HTTP status code or None)
        """
        try:
            # 1. Construct JSONRPC 2.0 request
            request_id = str(uuid4())
            message_id = str(uuid4())

            request_payload = {
                "jsonrpc": "2.0",
                "id": request_id,
                "method": "message/send",
                "params": {
                    "message": {
                        "role": "user",
                        "messageId": message_id,
                        "parts": [
                            {
                                "kind": "text",
                                "text": json.dumps(data, ensure_ascii=False),
                            }
                        ],
                    }
                },
            }

            logger.debug(f"Calling A2A server: {server_url}")

            # 2. Propagate trace context via HTTP headers
            headers = {"Content-Type": "application/json"}
            if langfuse:
                inject(headers)  # Inject traceparent header for W3C Trace Context
                if "traceparent" in headers:
                    logger.debug(
                        f"[Trace] Propagating trace context: {headers['traceparent'][:50]}..."
                    )

            # 3. Send HTTP POST request
            response = await self.http_client.post(
                server_url, json=request_payload, headers=headers
            )

            # 3. Check HTTP status
            status_code = response.status_code
            if status_code != 200:
                logger.error(f"HTTP error {status_code}: {response.text}")
                return None, status_code

            # 4. Parse JSONRPC response
            result = response.json()

            # 5. Check for JSONRPC errors
            if "error" in result:
                logger.error(f"JSONRPC error: {result['error']}")
                return None, status_code

            # 6. Extract result from artifacts
            if "result" not in result:
                logger.error("No result in response")
                return None, status_code

            result_data = result["result"]

            # Extract text from artifacts
            if "artifacts" in result_data and len(result_data["artifacts"]) > 0:
                artifact = result_data["artifacts"][0]
                if "parts" in artifact and len(artifact["parts"]) > 0:
                    part = artifact["parts"][0]
                    if "text" in part:
                        # Parse the JSON response
                        response_json = json.loads(part["text"])
                        logger.debug(f"Received response from {server_url}")
                        return response_json, status_code

            logger.error("Could not extract result from response")
            return None, status_code

        except httpx.RequestError as e:
            logger.error(f"Network error calling {server_url}: {e}")
            return None, None
        except json.JSONDecodeError as e:
            logger.error(f"JSON parse error: {e}")
            return None, None
        except Exception as e:
            logger.error(f"Unexpected error calling {server_url}: {e}", exc_info=True)
            return None, None

    def load_test_case(self):
        """Load test case using TestCaseLoader."""
        self.job_data = self.test_case_loader.load_test_case(self.test_case_name)

        logger.info(f"✅ Loaded test case: {self.test_case_name}")
        logger.info(f"   Position: {self.job_data.get('job_title', 'Unknown')}")
        logger.info(f"   Company: {self.job_data.get('company_name', 'Unknown')}")
        logger.info(f"   Candidates: {len(self.job_data.get('candidates_pool', []))}")

    async def analyze_job(self):
        """Step 1: Analyze job requirements via A2A Server."""
        logger.info(f"\n📋 Step 1: Job Requirements Analysis (A2A)")

        async def _execute():
            inputs = {
                "job_title": self.job_data.get("job_title"),
                "company_name": self.job_data.get("company_name"),
                "industry": self.job_data.get("industry"),
                "description": self.job_data.get("description"),
                "technical_requirements": self.job_data.get(
                    "technical_requirements", []
                ),
                "experience_requirements": self.job_data.get(
                    "experience_requirements", []
                ),
                "key_skills": self.job_data.get("key_skills"),
                "experience_level": self.job_data.get("experience_level"),
            }

            # Call A2A Server with tracing
            if langfuse:
                with langfuse.start_as_current_span(
                    name="a2a_call_job_analysis"
                ) as call_span:
                    try:
                        call_span.update(
                            metadata={
                                "agent_name": "Job Analysis Server",
                                "url": JOB_ANALYSIS_SERVER_URL,
                                "payload_keys": list(inputs.keys()),
                            }
                        )
                        logger.info(
                            f"Calling Job Analysis Server at {JOB_ANALYSIS_SERVER_URL}"
                        )
                        result, status_code = await self._call_a2a_server(
                            JOB_ANALYSIS_SERVER_URL, inputs
                        )
                        if status_code:
                            call_span.update(metadata={"http_status": status_code})
                    except Exception as span_error:
                        call_span.update(
                            metadata={
                                "error": str(span_error),
                                "error_type": type(span_error).__name__,
                                "completed": False,
                            }
                        )
                        raise
            else:
                logger.info(f"Calling Job Analysis Server at {JOB_ANALYSIS_SERVER_URL}")
                result, status_code = await self._call_a2a_server(JOB_ANALYSIS_SERVER_URL, inputs)

            if result is None:
                raise Exception("Job analysis failed - no response from server")

            # Extract analysis from response
            self.job_analysis_result = result.get("analysis", "")
            logger.info(f"✅ Job analysis completed")

        if langfuse:
            with langfuse.start_as_current_span(name="analyze_job") as span:
                try:
                    await _execute()
                    span.update(
                        metadata={
                            "job_title": self.job_data.get("job_title"),
                            "company_name": self.job_data.get("company_name"),
                            "completed": True,
                            "server": JOB_ANALYSIS_SERVER_URL,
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

    async def evaluate_candidates(self):
        """Step 2: Evaluate all candidates via A2A Server."""
        logger.info(f"\n👥 Step 2: Candidate Evaluation (A2A)")

        async def _execute():
            inputs = {
                "job_title": self.job_data.get("job_title"),
                "company_name": self.job_data.get("company_name"),
                "job_analysis_result": self.job_analysis_result,
                "candidates_pool": self.job_data.get("candidates_pool", []),
            }

            # Call A2A Server with tracing
            if langfuse:
                with langfuse.start_as_current_span(
                    name="a2a_call_candidate_evaluation"
                ) as call_span:
                    try:
                        call_span.update(
                            metadata={
                                "agent_name": "Candidate Evaluation Server",
                                "url": CANDIDATE_EVALUATION_SERVER_URL,
                                "payload_keys": list(inputs.keys()),
                            }
                        )
                        logger.info(
                            f"Calling Candidate Evaluation Server at {CANDIDATE_EVALUATION_SERVER_URL}"
                        )
                        result, status_code = await self._call_a2a_server(
                            CANDIDATE_EVALUATION_SERVER_URL, inputs
                        )
                        if status_code:
                            call_span.update(metadata={"http_status": status_code})
                    except Exception as span_error:
                        call_span.update(
                            metadata={
                                "error": str(span_error),
                                "error_type": type(span_error).__name__,
                                "completed": False,
                            }
                        )
                        raise
            else:
                logger.info(
                    f"Calling Candidate Evaluation Server at {CANDIDATE_EVALUATION_SERVER_URL}"
                )
                result, status_code = await self._call_a2a_server(
                    CANDIDATE_EVALUATION_SERVER_URL, inputs
                )

            if result is None:
                raise Exception("Candidate evaluation failed - no response from server")

            # Extract evaluation from response
            self.candidate_evaluation_result = result.get("evaluation", "")
            logger.info(f"✅ Candidate evaluation completed")

        if langfuse:
            with langfuse.start_as_current_span(name="evaluate_candidates") as span:
                try:
                    await _execute()
                    span.update(
                        metadata={
                            "candidates_count": len(
                                self.job_data.get("candidates_pool", [])
                            ),
                            "completed": True,
                            "server": CANDIDATE_EVALUATION_SERVER_URL,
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

    async def prepare_interviews(self):
        """Step 3: Prepare interview materials via A2A Server."""
        logger.info(f"\n💬 Step 3: Interview Communication Preparation (A2A)")

        async def _execute():
            inputs = {
                "job_title": self.job_data.get("job_title"),
                "company_name": self.job_data.get("company_name"),
                "job_analysis_result": self.job_analysis_result,
                "candidate_evaluation_result": self.candidate_evaluation_result,
            }

            # Call A2A Server with tracing
            if langfuse:
                with langfuse.start_as_current_span(
                    name="a2a_call_interview_communication"
                ) as call_span:
                    try:
                        call_span.update(
                            metadata={
                                "agent_name": "Interview Communication Server",
                                "url": INTERVIEW_COMMUNICATION_SERVER_URL,
                                "payload_keys": list(inputs.keys()),
                            }
                        )
                        logger.info(
                            f"Calling Interview Communication Server at {INTERVIEW_COMMUNICATION_SERVER_URL}"
                        )
                        result, status_code = await self._call_a2a_server(
                            INTERVIEW_COMMUNICATION_SERVER_URL, inputs
                        )
                        if status_code:
                            call_span.update(metadata={"http_status": status_code})
                    except Exception as span_error:
                        call_span.update(
                            metadata={
                                "error": str(span_error),
                                "error_type": type(span_error).__name__,
                                "completed": False,
                            }
                        )
                        raise
            else:
                logger.info(
                    f"Calling Interview Communication Server at {INTERVIEW_COMMUNICATION_SERVER_URL}"
                )
                result, status_code = await self._call_a2a_server(
                    INTERVIEW_COMMUNICATION_SERVER_URL, inputs
                )

            if result is None:
                raise Exception(
                    "Interview preparation failed - no response from server"
                )

            # Extract materials from response
            self.interview_communication_result = result.get("interview_materials", "")
            logger.info(f"✅ Interview preparation completed")

        if langfuse:
            with langfuse.start_as_current_span(name="prepare_interviews") as span:
                try:
                    await _execute()
                    span.update(
                        metadata={
                            "job_title": self.job_data.get("job_title"),
                            "completed": True,
                            "server": INTERVIEW_COMMUNICATION_SERVER_URL,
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

    def save_results(self):
        """Step 4: Save the complete results."""
        logger.info(f"\n💾 Step 4: Saving Results")

        # Create output directory
        output_dir = self.project_root / "test_results" / self.run_id
        output_dir.mkdir(parents=True, exist_ok=True)

        reports_dir = output_dir / "reports"
        reports_dir.mkdir(exist_ok=True)

        # Save job analysis report
        job_analysis_file = reports_dir / "1_job_requirements_analysis.md"
        with open(job_analysis_file, "w", encoding="utf-8") as f:
            f.write(f"# Job Requirements Analysis\n\n")
            f.write(f"**Position**: {self.job_data.get('job_title')}\n")
            f.write(f"**Company**: {self.job_data.get('company_name')}\n\n")
            f.write(self.job_analysis_result)

        # Save candidate evaluation report
        candidate_eval_file = reports_dir / "2_candidate_evaluation_report.md"
        with open(candidate_eval_file, "w", encoding="utf-8") as f:
            f.write(f"# Candidate Evaluation Report\n\n")
            f.write(f"**Position**: {self.job_data.get('job_title')}\n")
            f.write(
                f"**Candidates**: {len(self.job_data.get('candidates_pool', []))}\n\n"
            )
            f.write(self.candidate_evaluation_result)

        # Save interview materials
        interview_materials_file = reports_dir / "3_interview_materials.md"
        with open(interview_materials_file, "w", encoding="utf-8") as f:
            f.write(f"# Interview Materials\n\n")
            f.write(f"**Position**: {self.job_data.get('job_title')}\n\n")
            f.write(self.interview_communication_result)

        # Save combined report
        combined_report_file = reports_dir / "recruitment_report.md"
        with open(combined_report_file, "w", encoding="utf-8") as f:
            f.write(f"# Recruitment Campaign Report\n\n")
            f.write(f"**Position**: {self.job_data.get('job_title')}\n")
            f.write(f"**Company**: {self.job_data.get('company_name')}\n")
            f.write(
                f"**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
            )
            f.write(
                f"## 1. Job Requirements Analysis\n\n{self.job_analysis_result}\n\n"
            )
            f.write(
                f"## 2. Candidate Evaluation\n\n{self.candidate_evaluation_result}\n\n"
            )
            f.write(
                f"## 3. Interview Materials\n\n{self.interview_communication_result}\n"
            )

        # Save metadata
        metadata = RecruitmentMetadata(
            run_id=self.run_id,
            test_case=self.test_case_name,
            job_title=self.job_data.get("job_title", ""),
            company_name=self.job_data.get("company_name", ""),
            candidates_count=len(self.job_data.get("candidates_pool", [])),
            execution_time_seconds=round(
                (
                    datetime.now().timestamp()
                    - datetime.fromisoformat(self.start_time).timestamp()
                ),
                3,
            ),
            status="success",
            timestamp=datetime.now().isoformat(),
        )

        metadata_file = output_dir / "metadata.json"
        with open(metadata_file, "w", encoding="utf-8") as f:
            metadata_dict = metadata.dict()
            # Add trace_id and retry info to metadata
            metadata_dict["trace_id"] = (
                self.trace_id if self.trace_id else "No trace ID available"
            )
            metadata_dict["crew_retry_count"] = self.crew_retry_count
            metadata_dict["crew_total_attempts"] = self.crew_retry_count + 1
            metadata_dict["crew_retry_info"] = (
                "No crew retries needed"
                if self.crew_retry_count == 0
                else f"Crew succeeded after {self.crew_retry_count} retry(s)"
            )
            json.dump(metadata_dict, f, indent=2, ensure_ascii=False)

        logger.info(f"\n{'='*60}")
        logger.info(f"📚 Recruitment Results Successfully Saved!")
        logger.info(f"{'='*60}")
        logger.info(f"Output Directory: {output_dir}")
        logger.info(f"  - Job Analysis: 1_job_requirements_analysis.md")
        logger.info(f"  - Candidate Evaluation: 2_candidate_evaluation_report.md")
        logger.info(f"  - Interview Materials: 3_interview_materials.md")
        logger.info(f"  - Combined Report: recruitment_report.md")
        logger.info(f"  - Metadata: metadata.json")
        logger.info(f"{'='*60}")

        # Execution statistics
        duration = (
            datetime.now().timestamp()
            - datetime.fromisoformat(self.start_time).timestamp()
        )
        logger.info(f"\n📊 Orchestrator Execution Statistics:")
        logger.info(f"  - Crew attempts: {self.crew_retry_count + 1}")
        logger.info(
            f"  - Status: {'✅ SUCCESS' if self.workflow_result else '❌ FAILED'}"
        )
        logger.info(f"  - Duration: {duration:.2f} seconds")
        if self.crew_retry_count > 0:
            logger.info(
                f"  - Retry info: Succeeded after {self.crew_retry_count} crew retry(s)"
            )
        if self.trace_id:
            logger.info(f"  - Trace ID: {self.trace_id}")
        logger.info(f"{'='*60}\n")

    async def run(self):
        """Execute the complete recruitment workflow with A2A communication."""
        self.workflow_result = None  # Reset at start

        # Initialize HTTP client
        # No timeout for A2A servers running CrewAI workflows
        self.http_client = httpx.AsyncClient(timeout=None)

        try:
            if langfuse:
                # Create root trace and main span with retry mechanism
                try:
                    with langfuse.start_as_current_span(
                        name="recruitment_orchestrator"
                    ) as span:
                        # Store trace ID for later retrieval
                        self.trace_id = span.trace_id
                        logger.info(
                            f"[Langfuse] Trace created with ID: {self.trace_id}"
                        )

                        # Add metadata
                        span.update(
                            metadata={
                                "test_case": self.test_case_name,
                                "max_crew_retries": self.max_crew_retries,
                            }
                        )

                        # Retry loop for crew execution
                        while (
                            self.crew_retry_count <= self.max_crew_retries
                            and self.workflow_result is None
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
                                        f"[A2A] Starting execution attempt {self.crew_retry_count + 1}/{self.max_crew_retries + 1}"
                                    )

                                    # Execute workflow
                                    await self._run_workflow()
                                    self.workflow_result = True  # Mark as successful

                                    logger.info(
                                        f"[A2A] Execution attempt {self.crew_retry_count + 1} succeeded"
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
                                    self._reset_state()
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
                            }
                        )
                except Exception as span_error:
                    logger.error(f"[Langfuse] Failed to create main span: {span_error}")
                    # Don't execute fallback to avoid creating new traces
                    # The error will be handled by the outer exception handler
                    raise
            else:
                # No tracing available, execute with simple retry
                while (
                    self.crew_retry_count <= self.max_crew_retries
                    and self.workflow_result is None
                ):
                    try:
                        logger.info(
                            f"[A2A] Starting execution attempt {self.crew_retry_count + 1}/{self.max_crew_retries + 1}"
                        )
                        await self._run_workflow()
                        self.workflow_result = True
                        logger.info(
                            f"[A2A] Execution attempt {self.crew_retry_count + 1} succeeded"
                        )
                    except Exception as crew_error:
                        self.crew_retry_count += 1
                        logger.error(
                            f"[A2A] Execution attempt {self.crew_retry_count} failed: {str(crew_error)}"
                        )
                        if self.crew_retry_count <= self.max_crew_retries:
                            logger.info(
                                f"[A2A] Retrying... (attempt {self.crew_retry_count + 1}/{self.max_crew_retries + 1})"
                            )
                            self._reset_state()
                        else:
                            raise crew_error

        except Exception as e:
            logger.error(f"❌ Workflow failed: {e}", exc_info=True)
            raise
        finally:
            # Close HTTP client
            if self.http_client:
                await self.http_client.aclose()
                logger.debug("HTTP client closed")

            # Flush trace data
            if langfuse:
                try:
                    langfuse.flush()
                    logger.debug("[Langfuse] Trace data flushed")
                except Exception as flush_error:
                    logger.warning(f"[Langfuse] Failed to flush trace: {flush_error}")

            # Retrieve and save trace
            if self.trace_id:
                self._retrieve_and_save_trace()

    async def _run_workflow(self):
        """Internal method: Execute the workflow steps via A2A servers."""
        # Load test case
        self.load_test_case()

        # Step 1: Analyze job
        await self.analyze_job()

        # Step 2: Evaluate candidates
        await self.evaluate_candidates()

        # Step 3: Prepare interviews
        await self.prepare_interviews()

        # Step 4: Save results
        self.save_results()

        logger.info("✅ Recruitment workflow completed successfully via A2A!")

    def _retrieve_and_save_trace(self):
        """Retrieve trace data from Langfuse and save to local file."""
        if not self.trace_id:
            logger.warning("[Langfuse] No trace ID available")
            return

        output_dir = self.project_root / "test_results" / self.run_id
        output_dir.mkdir(parents=True, exist_ok=True)

        max_retries = 5
        retry_delay = 2  # seconds
        trace_saved = False

        logger.info(f"[Langfuse] Attempting to retrieve trace: {self.trace_id}")

        for attempt in range(max_retries):
            try:
                logger.info(
                    f"[Langfuse] Retrieval attempt {attempt + 1}/{max_retries}..."
                )

                # Use get_client() to get authenticated client
                langfuse_client = get_client()
                trace = langfuse_client.api.trace.get(self.trace_id)

                if trace:
                    # Save trace data to JSON file
                    trace_file_path = output_dir / "langfuse_trace.json"
                    with open(trace_file_path, "w", encoding="utf-8") as f:
                        json.dump(
                            trace.dict() if hasattr(trace, "dict") else trace,
                            f,
                            indent=2,
                            ensure_ascii=False,
                            default=str,
                        )
                    logger.info(
                        f"[Langfuse] ✅ Trace saved successfully to: {trace_file_path}"
                    )
                    logger.info(
                        f"[Langfuse] View at: {os.environ.get('LANGFUSE_HOST', 'http://localhost:3001')}/trace/{self.trace_id}"
                    )
                    trace_saved = True
                    break

            except Exception as e:
                error_msg = str(e).lower()
                error_type = type(e).__name__

                # Check if it's a NotFoundError or similar
                if "notfounderror" in error_type.lower() or "not found" in error_msg:
                    if attempt < max_retries - 1:
                        logger.info(
                            f"[Langfuse] Trace not yet available, waiting {retry_delay} seconds before retry..."
                        )
                        time.sleep(retry_delay)
                        continue
                    else:
                        logger.warning(
                            f"[Langfuse] Trace not found after {max_retries} attempts"
                        )
                else:
                    logger.warning(f"[Langfuse] Error retrieving trace: {e}")

                # On final attempt, save error details
                if attempt == max_retries - 1:
                    error_file_path = output_dir / "langfuse_trace_error.txt"
                    with open(error_file_path, "w", encoding="utf-8") as f:
                        f.write(f"Trace ID: {self.trace_id}\n")
                        f.write(f"Max retries attempted: {max_retries}\n")
                        f.write(f"Final error type: {error_type}\n")
                        f.write(f"Final error message: {str(e)}\n")
                        f.write(f"Timestamp: {datetime.now().isoformat()}\n")
                        f.write(
                            f"Possible cause: Trace not yet propagated to Langfuse backend\n"
                        )
                        f.write(
                            f"Recommendation: Check trace manually at {os.environ.get('LANGFUSE_HOST', 'http://localhost:3001')}/trace/{self.trace_id}\n"
                        )
                    logger.warning(
                        f"[Langfuse] Error details saved to: {error_file_path}"
                    )
                    break

        if not trace_saved and not self.trace_id:
            # No trace ID was generated
            no_trace_file_path = output_dir / "no_trace_info.txt"
            with open(no_trace_file_path, "w", encoding="utf-8") as f:
                f.write("No trace ID was generated during execution.\n")
                f.write("Possible reasons:\n")
                f.write("1. Langfuse span creation failed\n")
                f.write("2. Environment variables not properly set\n")
                f.write("3. Langfuse service unavailable\n")
                f.write(f"Timestamp: {datetime.now().isoformat()}\n")
            logger.warning(f"[Langfuse] No trace info saved to: {no_trace_file_path}")


async def async_main(argv: list[str] | None = None):
    """Async main entry point for the orchestrator."""
    parser = argparse.ArgumentParser(
        description="Recruitment Orchestrator - Coordinates A2A Agent Servers"
    )
    parser.add_argument(
        "test_case", type=str, help="Test case name (e.g., 'case_fullstack_001')"
    )

    args = parser.parse_args(argv)

    logger.info(f"Starting A2A Recruitment Workflow for: {args.test_case}")

    orchestrator = RecruitmentOrchestrator(args.test_case)
    await orchestrator.run()

    logger.info("A2A Recruitment Workflow Completed Successfully!")


def main(argv: list[str] | None = None):
    """Synchronous wrapper for main entry point."""
    import asyncio

    asyncio.run(async_main(argv))


if __name__ == "__main__":
    main()
