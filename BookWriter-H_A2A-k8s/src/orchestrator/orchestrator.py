"""A2A Orchestrator for Book Writer

Coordinates: outline generation -> chapter writing -> book review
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

load_dotenv(override=True)

import logging
from shared.trace_io import record_span_io

OUTLINE_GENERATOR_URL = os.getenv("OUTLINE_GENERATOR_A2A_URL", "http://outline-generator-service:11001")
CHAPTER_WRITER_URL = os.getenv("CHAPTER_WRITER_A2A_URL", "http://chapter-writer-service:11002")
BOOK_REVIEWER_URL = os.getenv("BOOK_REVIEWER_A2A_URL", "http://book-reviewer-service:11003")

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

logger.info(f"A2A Server Configuration:")
logger.info(f"  Outline Generator: {OUTLINE_GENERATOR_URL}")
logger.info(f"  Chapter Writer: {CHAPTER_WRITER_URL}")
logger.info(f"  Book Reviewer: {BOOK_REVIEWER_URL}")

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


class BookWritingOrchestrator:
    """Orchestrates the Book Writing workflow using A2A protocol servers."""

    def __init__(self, test_case_name: str):
        self.test_case_name = test_case_name
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.run_id = f"run_{self.session_id}"
        self.start_time = datetime.now().isoformat()
        self.trace_id: Optional[str] = None

        self.max_crew_retries = int(os.getenv("MAX_CREW_RETRIES", "0"))
        self.crew_retry_count = 0

        self.test_case: Dict[str, Any] = {}
        self.outline_result: Dict[str, Any] = {}
        self.chapter_result: Dict[str, Any] = {}
        self.review_result: Dict[str, Any] = {}

        self._executor = ThreadPoolExecutor(max_workers=4)
        self.a2a_calls = []  # Track A2A call details for tracing
        self.project_root = Path.cwd().absolute()

        logger.info(f"\n{'='*60}")
        logger.info(f"Book Writing Orchestrator - Test Case: {test_case_name}")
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


    async def generate_outline(self):
        logger.info(f"\nStep 1: Generating Outline")
        payload = {
            "topic": self.test_case.get("topic", ""),
            "goal": self.test_case.get("goal", ""),
        }
        result = await self.call_a2a_agent(OUTLINE_GENERATOR_URL, payload, "Outline Generator")
        self.outline_result = result
        logger.info(f"Outline generated: {len(json.dumps(result))} chars")
        logger.info("Cooldown 10s before next step...")
        await asyncio.sleep(10)

    async def write_chapter(self):
        logger.info(f"\nStep 2: Writing Chapter")
        chapters = self.outline_result.get("chapters", [])
        if chapters:
            first_chapter = chapters[0]
            chapter_title = first_chapter.get("title", first_chapter.get("chapter_title", "Chapter 1"))
            chapter_desc = first_chapter.get("description", first_chapter.get("chapter_description", ""))
        else:
            chapter_title = self.test_case.get("title", "Chapter 1")
            chapter_desc = "First chapter of the book"

        payload = {
            "chapter_title": chapter_title,
            "chapter_description": chapter_desc,
            "topic": self.test_case.get("topic", ""),
        }
        result = await self.call_a2a_agent(CHAPTER_WRITER_URL, payload, "Chapter Writer")
        self.chapter_result = result
        logger.info(f"Chapter written: {len(json.dumps(result))} chars")
        logger.info("Cooldown 10s before next step...")
        await asyncio.sleep(10)

    async def review_book(self):
        logger.info(f"\nStep 3: Reviewing Book")
        chapters = self.outline_result.get("chapters", [])
        payload = {
            "title": self.test_case.get("title", ""),
            "topic": self.test_case.get("topic", ""),
            "chapter_count": str(len(chapters)) if chapters else "1",
            "book_file_path": "/tmp/book_output.md",
            "goal": self.test_case.get("goal", ""),
        }
        result = await self.call_a2a_agent(BOOK_REVIEWER_URL, payload, "Book Reviewer")
        self.review_result = result
        logger.info(f"Review completed: {len(json.dumps(result))} chars")

    async def _run_workflow(self):
        await self.generate_outline()
        await self.write_chapter()
        await self.review_book()
        logger.info("Book writing workflow completed successfully!")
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
                        name="BookWriter"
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
                        logger.info(f"Cooldown 30s before retry...")
                        await asyncio.sleep(30)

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


async def main_async(test_case_file: str):
    start_time = time.time()

    if not test_case_file.endswith(".json"):
        test_case_file += ".json"

    test_case_path = Path("test_cases") / test_case_file
    logger.info(f"Loading test case: {test_case_path}")

    with open(test_case_path, "r", encoding="utf-8") as f:
        test_case = json.load(f)

    logger.info(f"Title: {test_case.get('title', 'Unknown')}")
    logger.info(f"Topic: {test_case.get('topic', 'Unknown')}")

    test_case_name = Path(test_case_file).stem
    result_dir = create_result_directory(test_case_name)
    logger.info(f"Results will be saved to: {result_dir}")

    with open(result_dir / "test_case.json", "w", encoding="utf-8") as f:
        json.dump(test_case, f, indent=2, ensure_ascii=False, default=str)

    try:
        orchestrator = BookWritingOrchestrator(test_case_name)
        orchestrator.test_case = test_case
        await orchestrator.run(result_dir)

        all_results = {
            "test_case": test_case_name,
            "outline": orchestrator.outline_result,
            "chapter": orchestrator.chapter_result,
            "review": orchestrator.review_result,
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

        logger.info(f"BOOK WRITING WORKFLOW COMPLETED SUCCESSFULLY!")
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
    parser = argparse.ArgumentParser(description="Book Writing Orchestrator - Coordinates A2A agents")
    parser.add_argument("test_case", nargs="?", type=str, help="Test case name (e.g., '001')")
    parser.add_argument("--test-case", dest="test_case_opt", type=str, help="Test case name (named)")
    parser.add_argument("--question-index", type=int, default=0, help="Question index (ignored)")
    args = parser.parse_args(argv)
    case = args.test_case or args.test_case_opt or "001"
    asyncio.run(main_async(case))


if __name__ == "__main__":
    main()
