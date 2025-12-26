"""A2A Orchestrator for Book Writing Flow

This orchestrator coordinates the three A2A servers to execute the complete
book writing workflow: outline generation → chapter writing → book review.
"""

import argparse
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Optional
from uuid import uuid4

import httpx
from dotenv import load_dotenv
from langfuse import Langfuse, get_client
from openinference.instrumentation.crewai import CrewAIInstrumentor
from openinference.instrumentation.litellm import LiteLLMInstrumentor
from opentelemetry.propagate import inject

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from shared.types import Chapter, ChapterOutline, BookOutline

# Load environment variables (reload to get latest values from A2A servers)
load_dotenv(override=True)

# A2A Server URLs (read from environment)
import os
import logging

# Support both old and new environment variable names for backward compatibility
OUTLINE_GENERATOR_URL = os.getenv("OUTLINE_GENERATOR_URL") or os.getenv(
    "OUTLINE_CREW_URL", "http://localhost:10001"
)
CHAPTER_WRITER_URL = os.getenv("CHAPTER_WRITER_URL", "http://localhost:10002")
BOOK_REVIEWER_URL = os.getenv("BOOK_REVIEWER_URL", "http://localhost:10003")

# Optional: Basic Auth credentials for A2A servers
BASIC_AUTH_USERNAME = os.getenv("BASIC_AUTH_USERNAME")
BASIC_AUTH_PASSWORD = os.getenv("BASIC_AUTH_PASSWORD")

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Log configuration
logger.info(f"A2A Server Configuration:")
logger.info(f"  Outline Generator: {OUTLINE_GENERATOR_URL}")
logger.info(f"  Chapter Writer: {CHAPTER_WRITER_URL}")
logger.info(f"  Book Reviewer: {BOOK_REVIEWER_URL}")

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


class BookWritingOrchestrator:
    """Orchestrates the Book Writing workflow using A2A protocol servers."""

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

        # Book data
        self.topic: str = ""
        self.goal: str = ""
        self.title: str = ""
        self.book_outline: List[ChapterOutline] = []
        self.chapters: List[Chapter] = []
        self.review_feedback: str = ""

        # HTTP client for A2A communication
        # Chapter writing can take 10-15 minutes for complex topics with research and multiple LLM calls
        self.client = httpx.AsyncClient(
            timeout=None
        )  # 20 min timeout for long operations

        # Get absolute project root path
        self.project_root = Path.cwd().absolute()

        # Create run ID file for MCP server
        run_id_file = self.project_root / "test_results" / ".current_run_id"
        run_id_file.parent.mkdir(parents=True, exist_ok=True)
        with open(run_id_file, "w", encoding="utf-8") as f:
            f.write(f"{self.run_id}\n{self.project_root}")

        logger.info(f"\n{'='*60}")
        logger.info(f"Book Writing Orchestrator - Test Case: {test_case_name}")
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

            # Add authentication if configured
            if BASIC_AUTH_USERNAME and BASIC_AUTH_PASSWORD:
                auth = httpx.BasicAuth(BASIC_AUTH_USERNAME, BASIC_AUTH_PASSWORD)
            else:
                auth = None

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

    async def generate_outline(self):
        """Step 1: Generate book outline."""
        logger.info(f"\n📚 Step 1: Generating Book Outline")
        logger.info(f"Topic: {self.topic[:100]}...")

        async def _execute():
            payload = {"topic": self.topic, "goal": self.goal}

            result = await self.call_a2a_agent(
                OUTLINE_GENERATOR_URL, payload, "Outline Generator"
            )

            # Parse chapters
            self.book_outline = [
                ChapterOutline(title=ch["title"], description=ch["description"])
                for ch in result["chapters"]
            ]

            logger.info(f"✅ Generated outline with {len(self.book_outline)} chapters:")
            for i, ch in enumerate(self.book_outline, 1):
                logger.info(f"  {i}. {ch.title}")

        if langfuse:
            with langfuse.start_as_current_span(name="generate_outline") as span:
                try:
                    await _execute()
                    span.update(
                        metadata={
                            "chapters_count": len(self.book_outline),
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

    async def write_single_chapter(
        self, chapter_outline: ChapterOutline, index: int, max_retries: int = 2
    ) -> Chapter:
        """Write a single chapter with retry mechanism.

        Args:
            chapter_outline: Chapter outline to write
            index: Chapter index (1-based)
            max_retries: Maximum number of retry attempts

        Returns:
            Completed chapter
        """
        for attempt in range(max_retries):
            try:
                logger.info(
                    f"📝 Writing chapter {index}: {chapter_outline.title}"
                    + (f" (retry {attempt}/{max_retries-1})" if attempt > 0 else "")
                )

                payload = {
                    "chapter_title": chapter_outline.title,
                    "chapter_description": chapter_outline.description,
                    "topic": self.topic,
                    "goal": self.goal,
                    "book_outline": [
                        {"title": ch.title, "description": ch.description}
                        for ch in self.book_outline
                    ],
                }

                result = await self.call_a2a_agent(
                    CHAPTER_WRITER_URL,
                    payload,
                    f"Chapter Writer ({chapter_outline.title[:30]})",
                )

                chapter = Chapter(title=result["title"], content=result["content"])
                logger.info(
                    f"✅ Completed chapter {index}: {len(chapter.content)} characters"
                )
                return chapter

            except Exception as e:
                if attempt < max_retries - 1:
                    logger.warning(
                        f"⚠️  Chapter {index} failed (attempt {attempt+1}): {str(e)[:100]}"
                    )
                    logger.info(f"🔄 Retrying chapter {index} in 10 seconds...")
                    await asyncio.sleep(10)
                else:
                    logger.error(
                        f"❌ Chapter {index} failed after {max_retries} attempts: {e}"
                    )
                    raise

    async def write_chapters(self, batch_size: int = 4):
        """Step 2: Write all chapters in batches to reduce timeout risk.

        Args:
            batch_size: Number of chapters to write concurrently per batch
                       (default: 4, balances speed and reliability)
        """
        total_chapters = len(self.book_outline)
        logger.info(
            f"\n✍️  Step 2: Writing {total_chapters} Chapters (Batch size: {batch_size})"
        )

        async def _execute():
            self.chapters = [None] * total_chapters

            # Process chapters in batches
            for batch_num, batch_start in enumerate(
                range(0, total_chapters, batch_size), 1
            ):
                batch_end = min(batch_start + batch_size, total_chapters)
                batch_indices = range(batch_start, batch_end)

                logger.info(
                    f"\n📦 Batch {batch_num}: Writing chapters {batch_start+1}-{batch_end}"
                )

                # Create tasks for this batch
                tasks = [
                    self.write_single_chapter(self.book_outline[i], i + 1)
                    for i in batch_indices
                ]

                # Execute batch concurrently
                batch_results = await asyncio.gather(*tasks)

                # Store results
                for i, chapter in zip(batch_indices, batch_results):
                    self.chapters[i] = chapter

                logger.info(
                    f"✅ Batch {batch_num} completed ({len(batch_results)} chapters)"
                )

                # Flush after each batch
                if langfuse:
                    langfuse.flush()
                    await asyncio.sleep(0.5)

            total_words = sum(len(ch.content.split()) for ch in self.chapters)
            logger.info(
                f"\n✅ All {total_chapters} chapters completed! Total words: {total_words}"
            )

        if langfuse:
            with langfuse.start_as_current_span(name="write_chapters") as span:
                try:
                    await _execute()
                    span.update(
                        metadata={
                            "chapters_count": len(self.chapters),
                            "total_words": sum(
                                len(ch.content.split()) for ch in self.chapters
                            ),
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

    async def review_book(self):
        """Step 3: Review the complete book."""
        logger.info(f"\n🔍 Step 3: Reviewing Complete Book")

        async def _execute():
            # Read the saved book file
            with open(self.book_filename, "r", encoding="utf-8") as f:
                book_content = f.read()
            
            payload = {
                "topic": self.topic,
                "goal": self.goal,
                "title": self.title,
                "book_outline": [
                    {"title": ch.title, "description": ch.description}
                    for ch in self.book_outline
                ],
                "chapter_count": len(self.chapters),
                "book_file_path": str(self.book_filename),
                "chapters": book_content,  # Pass as string for compatibility
            }

            result = await self.call_a2a_agent(
                BOOK_REVIEWER_URL, payload, "Book Reviewer"
            )

            self.review_feedback = result.get("review", "")
            logger.info(f"✅ Book review completed")
            logger.info(f"Review feedback: {self.review_feedback[:200]}...")

        if langfuse:
            with langfuse.start_as_current_span(name="review_book") as span:
                try:
                    await _execute()
                    span.update(
                        metadata={
                            "review_length": len(self.review_feedback),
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

    def save_book_files(self):
        """Step 3.5: Save book and chapter files (before review)."""
        logger.info(f"\n💾 Step 3.5: Saving Book Files")

        # Create output directory
        self.output_dir = self.project_root / "test_results" / self.run_id
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Combine chapters into complete book
        book_content = ""
        for chapter in self.chapters:
            book_content += f"# {chapter.title}\n\n{chapter.content}\n\n"

        # Save complete book
        safe_title = self.title.replace(" ", "_").replace("/", "_")
        self.book_filename = self.output_dir / f"{safe_title}.md"
        with open(self.book_filename, "w", encoding="utf-8") as f:
            f.write(book_content)

        # Save individual chapters
        self.chapters_dir = self.output_dir / "chapters"
        self.chapters_dir.mkdir(exist_ok=True)
        for i, chapter in enumerate(self.chapters, 1):
            chapter_filename = (
                self.chapters_dir
                / f"{i:02d}_{chapter.title.replace(' ', '_').replace('/', '_')[:50]}.md"
            )
            with open(chapter_filename, "w", encoding="utf-8") as f:
                f.write(f"# {chapter.title}\n\n{chapter.content}")
        
        logger.info(f"✅ Book files saved to: {self.output_dir}")
    
    def save_metadata(self):
        """Step 4: Save metadata after review."""
        logger.info(f"\n💾 Step 4: Saving Metadata")
        
        # Calculate book statistics from saved file
        with open(self.book_filename, "r", encoding="utf-8") as f:
            book_content = f.read()
        
        safe_title = self.title.replace(" ", "_").replace("/", "_")
        
        # Prepare metadata
        metadata = {
            "run_info": {
                "run_id": self.run_id,
                "session_id": self.session_id,
                "start_time": self.start_time,
                "end_time": datetime.now().isoformat(),
                "test_case": self.test_case_name,
                "trace_id": self.trace_id if self.trace_id else "No trace ID available",
                "crew_retry_count": self.crew_retry_count,
                "crew_total_attempts": self.crew_retry_count + 1,
                "crew_retry_info": (
                    "No crew retries needed"
                    if self.crew_retry_count == 0
                    else f"Crew succeeded after {self.crew_retry_count} retry(s)"
                ),
            },
            "book_info": {
                "title": self.title,
                "topic": self.topic,
                "goal": self.goal,
            },
            "statistics": {
                "chapters_count": len(self.chapters),
                "total_word_count": len(book_content.split()),
                "avg_chapter_words": (
                    round(len(book_content.split()) / len(self.chapters))
                    if self.chapters
                    else 0
                ),
                "chapter_word_counts": [
                    {"chapter": ch.title, "words": len(ch.content.split())}
                    for ch in self.chapters
                ],
            },
            "outline": [
                {"title": ch.title, "description": ch.description}
                for ch in self.book_outline
            ],
            "review": self.review_feedback,
            "files": {
                "complete_book": f"{safe_title}.md",
                "chapters_directory": "chapters/",
            },
        }

        metadata_filename = self.output_dir / "metadata.json"
        with open(metadata_filename, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2, ensure_ascii=False)

        logger.info(f"\n{'='*60}")
        logger.info(f"📚 Book Workflow Completed!")
        logger.info(f"{'='*60}")
        logger.info(f"Output Directory: {self.output_dir}")
        logger.info(f"  - Complete book: {self.book_filename.name}")
        logger.info(f"  - Metadata: {metadata_filename.name}")
        logger.info(f"  - Individual chapters: chapters/")
        logger.info(f"\n📊 Statistics:")
        logger.info(f"  - Total chapters: {len(self.chapters)}")
        logger.info(f"  - Total words: {len(book_content.split())}")
        logger.info(
            f"  - Avg per chapter: {round(len(book_content.split()) / len(self.chapters))} words"
        )
        logger.info(f"{'='*60}\n")

    async def _run_workflow(self):
        """Internal workflow execution (wrapped by tracing)."""
        # Step 1: Generate outline
        await self.generate_outline()

        # Step 2: Write all chapters concurrently
        await self.write_chapters()

        # Step 3.5: Save book files (before review)
        self.save_book_files()

        # Step 4: Review the book (using saved files)
        await self.review_book()

        # Step 5: Save metadata (after review)
        self.save_metadata()

        logger.info("✅ Book writing workflow completed successfully!")

    async def _retrieve_and_save_trace(self):
        """Retrieve and save trace data from Langfuse backend."""
        if not self.trace_id:
            return

        # Wait for remote spans to be flushed to backend
        logger.info("[Langfuse] Waiting for remote spans to be flushed...")
        await asyncio.sleep(15)

        # Create output directory
        session_dir = Path(f"test_results/{self.run_id}")
        session_dir.mkdir(parents=True, exist_ok=True)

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
                    trace_file = session_dir / "langfuse_trace.json"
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

    async def run(self, topic: str, goal: str, title: str):
        """Execute the complete book writing workflow.

        Args:
            topic: Book topic
            goal: Book goal and target audience
            title: Book title
        """
        self.topic = topic
        self.goal = goal
        self.title = title

        workflow_result = None

        try:
            # Execute workflow with tracing and retry
            if langfuse:
                try:
                    with langfuse.start_as_current_span(
                        name="book_writing_orchestrator"
                    ) as span:
                        # Store trace ID for later retrieval
                        self.trace_id = span.trace_id

                        # Add metadata
                        span.update(
                            metadata={
                                "session_id": self.session_id,
                                "run_id": self.run_id,
                                "topic": topic[:100],
                                "title": title,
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
                                    await self._run_workflow()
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
                                    self.book_outline = []
                                    self.chapters = []
                                    self.review_feedback = ""
                                else:
                                    logger.error(
                                        f"[Crew] Max retries ({self.max_crew_retries}) reached. Giving up."
                                    )
                                    raise crew_error

                        # Update completion status
                        span.update(
                            metadata={
                                "completed": True,
                                "chapters_count": len(self.chapters),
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
                    and workflow_result is None
                ):
                    try:
                        logger.info(
                            f"[Crew] Starting execution attempt {self.crew_retry_count + 1}/{self.max_crew_retries + 1}"
                        )
                        await self._run_workflow()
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
                            self.book_outline = []
                            self.chapters = []
                            self.review_feedback = ""
                        else:
                            raise crew_error

        except Exception as e:
            logger.error(f"❌ Workflow failed: {e}", exc_info=True)
            raise

        finally:
            # Flush Langfuse data
            if langfuse:
                logger.info("[Langfuse] Flushing trace data...")
                langfuse.flush()
                await asyncio.sleep(1.0)  # Wait for async operations

            # Retrieve and save trace data
            if self.trace_id:
                await self._retrieve_and_save_trace()

            await self.client.aclose()


def load_test_case(test_case_file: str) -> dict:
    """Load test case from JSON file."""
    test_case_path = Path("test_cases") / test_case_file

    if not test_case_path.exists():
        raise FileNotFoundError(f"Test case not found: {test_case_path}")

    with open(test_case_path, "r", encoding="utf-8") as f:
        test_case = json.load(f)

    # Validate required fields
    required_fields = ["topic", "goal", "title"]
    for field in required_fields:
        if field not in test_case:
            raise ValueError(f"Test case missing required field: {field}")

    return test_case


async def main_async(test_case_file: str):
    """Main async entry point."""
    logger.info(f"Loading test case: {test_case_file}")
    test_case = load_test_case(test_case_file)

    logger.info(f"Starting Book Writing Workflow")
    logger.info(f"Topic: {test_case['topic'][:100]}...")
    logger.info(f"Title: {test_case.get('title', 'Not specified')}")

    orchestrator = BookWritingOrchestrator(Path(test_case_file).stem)

    await orchestrator.run(
        topic=test_case["topic"], goal=test_case["goal"], title=test_case["title"]
    )

    logger.info("Book Writing Workflow Completed Successfully!")


def main(argv: list[str] | None = None):
    """Main entry point for the orchestrator."""
    parser = argparse.ArgumentParser(
        description="Book Writing Orchestrator - Coordinates A2A agents to write books"
    )
    parser.add_argument(
        "test_case",
        type=str,
        help="Test case name (e.g., 'ai_trends_2024' for ai_trends_2024.json)",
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
