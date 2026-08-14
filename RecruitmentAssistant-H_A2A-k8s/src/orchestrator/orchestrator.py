"""A2A Orchestrator for Recruitment Assistant

Coordinates: job analysis -> candidate evaluation -> interview communication
"""

import argparse
import asyncio
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional
from uuid import uuid4

import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from dotenv import load_dotenv
from langfuse import Langfuse, get_client
from openinference.instrumentation.crewai import CrewAIInstrumentor
from openinference.instrumentation.litellm import LiteLLMInstrumentor
from opentelemetry.propagate import inject

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from test_cases.test_case_loader import TestCaseLoader

load_dotenv(override=True)

import logging
from shared.trace_io import record_span_io

JOB_ANALYSIS_URL = os.getenv("JOB_ANALYSIS_A2A_URL", "http://job-analysis-service:11003")
CANDIDATE_EVALUATION_URL = os.getenv("CANDIDATE_EVALUATION_A2A_URL", "http://candidate-evaluation-service:11001")
INTERVIEW_COMMUNICATION_URL = os.getenv("INTERVIEW_COMMUNICATION_A2A_URL", "http://interview-communication-service:11002")

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

logger.info(f"A2A Server Configuration:")
logger.info(f"  Job Analysis: {JOB_ANALYSIS_URL}")
logger.info(f"  Candidate Evaluation: {CANDIDATE_EVALUATION_URL}")
logger.info(f"  Interview Communication: {INTERVIEW_COMMUNICATION_URL}")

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


class RecruitmentOrchestrator:
    """Orchestrates the Recruitment workflow using A2A protocol servers."""

    def __init__(self, test_case_name: str):
        self.test_case_name = test_case_name
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.run_id = f"run_{self.session_id}"
        self.start_time = datetime.now().isoformat()
        self.trace_id: Optional[str] = None

        self.max_crew_retries = int(os.getenv("MAX_CREW_RETRIES", "0"))
        self.crew_retry_count = 0

        self.job_data: Dict[str, Any] = {}
        self.job_analysis_result: Dict[str, Any] = {}
        self.candidate_evaluation_result: Dict[str, Any] = {}
        self.interview_result: Dict[str, Any] = {}

        self._executor = ThreadPoolExecutor(max_workers=4)
        self.a2a_calls = []  # Track A2A call details for tracing
        self.project_root = Path.cwd().absolute()

        logger.info(f"\n{'='*60}")
        logger.info(f"Recruitment Orchestrator - Test Case: {test_case_name}")
        logger.info(f"Run ID: {self.run_id}")
        logger.info(f"{'='*60}\n")

    async def call_a2a_agent(self, url: str, payload: dict, agent_name: str) -> dict:
        logger.info(f"Calling {agent_name}...")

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

        headers = {"Content-Type": "application/json"}
        if langfuse:
            inject(headers)

        data = json.dumps(a2a_request).encode('utf-8')
        req = urllib.request.Request(url, data=data, headers=headers, method='POST')

        def _do_post():
            resp = urllib.request.urlopen(req, timeout=600)
            return resp

        resp = await asyncio.get_running_loop().run_in_executor(self._executor, _do_post)

        class FakeResponse:
            def __init__(self, resp):
                self.status_code = resp.status
                self._body = resp.read()
            def json(self):
                return json.loads(self._body)

        response = FakeResponse(resp)

        result = response.json()

        if "error" in result:
            error_msg = result["error"].get("message", str(result["error"]))
            logger.error(f"JSONRPC error from {agent_name}: {error_msg}")
            raise ValueError(f"JSONRPC error from {agent_name}: {error_msg}")

        if "result" in result:
            message_result = result["result"]
            result_kind = message_result.get("kind", message_result.get("type", "unknown"))

            # Try artifacts first (handles task/taskResult or no-kind responses)
            artifacts = message_result.get("artifacts", [])
            if artifacts:
                artifact_parts = artifacts[0].get("parts", [])
                if artifact_parts:
                    text_content = artifact_parts[0].get("text", "")
                    try:
                        data = json.loads(text_content)
                    except json.JSONDecodeError:
                        data = {"raw": text_content}
                    logger.info(f"OK {agent_name} completed successfully")
                    self.a2a_calls.append({
                        "agent": agent_name,
                        "url": url,
                        "input": json.dumps(payload, ensure_ascii=False)[:2000],
                        "output": json.dumps(data, ensure_ascii=False)[:2000],
                    })
                    return data

            # Fall back to message kind
            if result_kind == "message":
                parts = message_result.get("parts", [])
                if parts:
                    first_part = parts[0]
                    text_content = first_part.get("text", "")
                    try:
                        data = json.loads(text_content)
                    except json.JSONDecodeError:
                        data = {"raw": text_content}
                    logger.info(f"OK {agent_name} completed successfully")
                    self.a2a_calls.append({
                        "agent": agent_name,
                        "url": url,
                        "input": json.dumps(payload, ensure_ascii=False)[:2000],
                        "output": json.dumps(data, ensure_ascii=False)[:2000],
                    })
                    return data

        logger.error(f"Could not extract data from response: {json.dumps(result, indent=2)[:1000]}")
        raise ValueError(f"Unexpected response format from {agent_name}")


    async def analyze_job(self):
        logger.info(f"\nStep 1: Analyzing Job")
        # Pass raw job_data directly (agent expects job_title, company_name, etc.)
        result = await self.call_a2a_agent(JOB_ANALYSIS_URL, self.job_data, "Job Analysis")
        self.job_analysis_result = result
        logger.info(f"Job analysis completed: {len(json.dumps(result))} chars")
        # Cooldown between API-intensive steps to avoid rate limits
        logger.info("Cooldown 10s before next step...")
        await asyncio.sleep(10)

    async def evaluate_candidates(self):
        logger.info(f"\nStep 2: Evaluating Candidates")
        # Merge job_data with job_analysis_result; agent expects job_title, candidates_pool, job_analysis_result
        payload = dict(self.job_data)
        payload["job_analysis_result"] = self.job_analysis_result
        result = await self.call_a2a_agent(CANDIDATE_EVALUATION_URL, payload, "Candidate Evaluation")
        self.candidate_evaluation_result = result
        logger.info(f"Candidate evaluation completed: {len(json.dumps(result))} chars")
        # Cooldown between API-intensive steps to avoid rate limits
        logger.info("Cooldown 10s before next step...")
        await asyncio.sleep(10)

    async def communicate_interviews(self):
        logger.info(f"\nStep 3: Interview Communication")
        # Merge job_data with evaluation result; agent expects job_title, company_name, evaluation data
        payload = dict(self.job_data)
        payload["evaluation_result"] = self.candidate_evaluation_result
        result = await self.call_a2a_agent(INTERVIEW_COMMUNICATION_URL, payload, "Interview Communication")
        self.interview_result = result
        logger.info(f"Interview communication completed: {len(json.dumps(result))} chars")

    async def _run_workflow(self):
        await self.analyze_job()
        await self.evaluate_candidates()
        await self.communicate_interviews()
        logger.info("Recruitment workflow completed successfully!")
        # Record A2A communication on parent span
        try:
            if langfuse and self.a2a_calls:
                langfuse.update_current_span(output=json.dumps(self.a2a_calls, ensure_ascii=False))
        except Exception:
            pass

    async def run(self, result_dir: Path):
        workflow_result = None

        try:
            if langfuse:
                try:
                    with langfuse.start_as_current_span(
                        name="Recruitment"
                    ) as span:
                        self.trace_id = span.trace_id
                        span.update(metadata={
                            "session_id": self.session_id,
                            "run_id": self.run_id,
                            "test_case": self.test_case_name,
                        })
                        logger.info(f"[Langfuse] Trace ID: {self.trace_id}")

                        while self.crew_retry_count <= self.max_crew_retries and workflow_result is None:
                            try:
                                with langfuse.start_as_current_span(name="execute"):
                                    logger.info(f"[Crew] Attempt {self.crew_retry_count + 1}/{self.max_crew_retries + 1}")
                                    await self._run_workflow()
                                    workflow_result = True
                            except Exception as crew_error:
                                self.crew_retry_count += 1
                                logger.error(f"[Crew] Attempt {self.crew_retry_count} failed: {crew_error}")
                                if self.crew_retry_count > self.max_crew_retries:
                                    raise crew_error
                                logger.info(f"[Crew] Cooldown 30s before retry...")
                                await asyncio.sleep(30)

                        span.update(metadata={"completed": True})
                except Exception as span_error:
                    logger.error(f"[Langfuse] Failed to create main span: {span_error}")
                    raise
            else:
                while self.crew_retry_count <= self.max_crew_retries and workflow_result is None:
                    try:
                        await self._run_workflow()
                        workflow_result = True
                    except Exception as crew_error:
                        self.crew_retry_count += 1
                        if self.crew_retry_count > self.max_crew_retries:
                            raise crew_error

        except Exception as e:
            logger.error(f"Workflow failed: {e}", exc_info=True)
            raise

        finally:
            if langfuse:
                try:
                    logger.info("[Langfuse] Flushing trace data...")
                    langfuse.flush()
                    await asyncio.sleep(1.0)
                except Exception as flush_error:
                    logger.warning(f"[Langfuse] Failed to flush: {flush_error}")

            self._executor.shutdown(wait=False)


def create_result_directory(test_case_name: str) -> Path:
    root_dir = Path.cwd()
    results_dir = root_dir / "test_results"
    results_dir.mkdir(exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    test_name_clean = "".join(c for c in test_case_name if c.isalnum() or c in ("_", "-")).rstrip()
    result_subdir = results_dir / f"{timestamp}_{test_name_clean}"
    result_subdir.mkdir(exist_ok=True)
    return result_subdir


async def main_async(test_case_name: str):
    start_time = time.time()

    logger.info(f"Loading test case: {test_case_name}")
    loader = TestCaseLoader()
    job_data = loader.load_test_case(test_case_name)
    logger.info(f"Job: {job_data.get('job_title', 'Unknown')} at {job_data.get('company_name', 'Unknown')}")
    logger.info(f"Candidates: {len(job_data.get('candidates_pool', []))}")

    result_dir = create_result_directory(test_case_name)
    logger.info(f"Results will be saved to: {result_dir}")

    with open(result_dir / "test_case.json", "w", encoding="utf-8") as f:
        json.dump(job_data, f, indent=2, ensure_ascii=False, default=str)

    try:
        orchestrator = RecruitmentOrchestrator(test_case_name)
        orchestrator.job_data = job_data
        await orchestrator.run(result_dir)

        all_results = {
            "test_case": test_case_name,
            "job_analysis": orchestrator.job_analysis_result,
            "candidate_evaluation": orchestrator.candidate_evaluation_result,
            "interview_communication": orchestrator.interview_result,
        }

        with open(result_dir / "results.json", "w", encoding="utf-8") as f:
            json.dump(all_results, f, indent=2, ensure_ascii=False, default=str)

        execution_time = time.time() - start_time

        with open(result_dir / "session_info.json", "w", encoding="utf-8") as f:
            json.dump({
                "test_case": test_case_name,
                "status": "success",
                "execution_time_seconds": round(execution_time, 3),
                "trace_id": orchestrator.trace_id,
                "timestamp": datetime.now().isoformat(),
            }, f, indent=2, ensure_ascii=False)

        logger.info(f"\n{'='*60}")
        # Retrieve and save trace data via direct HTTP
        if orchestrator.trace_id:
            import time as _time
            _time.sleep(3)
            from shared.langfuse_retrieve import save_trace_json
            for _a in range(5):
                if save_trace_json(orchestrator.trace_id, result_dir, logger=logger):
                    break
                if _a < 4:
                    _time.sleep(2)

        logger.info(f"RECRUITMENT WORKFLOW COMPLETED SUCCESSFULLY!")
        logger.info(f"{'='*60}")
        logger.info(f"Test Case: {test_case_name}")
        logger.info(f"Execution Time: {execution_time:.1f}s")
        logger.info(f"Results: {result_dir}")

    except Exception as e:
        execution_time = time.time() - start_time
        logger.error(f"Error: {e}", exc_info=True)

        with open(result_dir / "session_info.json", "w", encoding="utf-8") as f:
            json.dump({
                "test_case": test_case_name,
                "status": "error",
                "error": str(e),
                "execution_time_seconds": round(execution_time, 3),
                "timestamp": datetime.now().isoformat(),
            }, f, indent=2, ensure_ascii=False)
        raise


def main(argv: list[str] | None = None):
    parser = argparse.ArgumentParser(description="Recruitment Orchestrator - Coordinates A2A agents")
    parser.add_argument("test_case", type=str, help="Test case name (e.g., 'case_001')")
    args = parser.parse_args(argv)
    test_case_name = args.test_case
    if not test_case_name.startswith("case_"):
        test_case_name = f"case_{test_case_name}"
    asyncio.run(main_async(test_case_name))


if __name__ == "__main__":
    main()
