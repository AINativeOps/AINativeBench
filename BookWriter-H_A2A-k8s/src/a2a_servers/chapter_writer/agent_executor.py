"""Chapter Writer Agent Executor - Layer 2: A2A Protocol Bridge

This module translates between A2A RequestContext and CrewAI format.
"""

import json
import logging
import os
from typing import Any

from a2a.server.agent_execution import AgentExecutor, RequestContext
from langfuse import Langfuse
from openinference.instrumentation.crewai import CrewAIInstrumentor
from openinference.instrumentation.litellm import LiteLLMInstrumentor
from a2a.server.events import EventQueue
from a2a.types import (
    InvalidParamsError,
    Part,
    TextPart,
    UnsupportedOperationError,
)
from a2a.utils import (
    completed_task,
    new_artifact,
)
from a2a.utils.errors import ServerError

from .agent import ChapterWriterAgent
from ..crewai_memory_tracing import setup_memory_tracing
from shared.trace_io import record_span_io

logger = logging.getLogger(__name__)

# Initialize Langfuse client
try:
    langfuse = Langfuse(
        secret_key=os.environ.get("LANGFUSE_SECRET_KEY"),
        public_key=os.environ.get("LANGFUSE_PUBLIC_KEY"),
        host=os.environ.get("LANGFUSE_HOST", "http://localhost:3000"),
    )
    # Enable auto-instrumentation for CrewAI and LiteLLM
    CrewAIInstrumentor().instrument(skip_dep_check=True)
    LiteLLMInstrumentor().instrument()
    setup_memory_tracing(langfuse)
    logger.info(
        "[Langfuse] Chapter Writer Executor client initialized with instrumentation and memory tracing"
    )
except Exception as e:
    logger.warning(f"[Langfuse] Failed to initialize: {e}")
    langfuse = None


class ChapterWriterExecutor(AgentExecutor):
    """Executor that handles A2A protocol interactions for Chapter Writer."""

    def __init__(self) -> None:
        """Initialize the executor with Chapter Writer agent."""
        self.agent = ChapterWriterAgent()
        logger.info("ChapterWriterExecutor initialized")

    async def execute(
        self,
        context: RequestContext,
        event_queue: EventQueue,
    ) -> None:
        """Execute the chapter writing task.

        This method is called by the A2A server when a task is received.

        Args:
            context: Contains the incoming message and session information
            event_queue: Queue for sending events back to the client
        """
        logger.info(
            f"Received chapter writing request: task_id={context.task_id}, context_id={context.context_id}"
        )

        # Step 1: Validate the request
        error = self._validate_request(context)
        if error:
            logger.error(f"Request validation failed: {error}")
            raise ServerError(error=InvalidParamsError(message=error))

        # Step 2: Extract request data from the A2A message
        try:
            request_data = self._extract_request_data(context)
            logger.info(
                f"Processing chapter: {request_data.get('chapter_title', '')[:50]}..."
            )
        except Exception as e:
            logger.error(f"Error extracting request data: {e}")
            raise ServerError(
                error=InvalidParamsError(message=f"Invalid request data format: {e}")
            )

        # Step 3: Invoke the Chapter Writer agent with tracing
        try:
            if langfuse:
                with langfuse.start_as_current_span(
                    name="chapter_writer_server_execution"
                ) as span:
                    try:
                        span.update(
                            metadata={
                                "task_id": context.task_id,
                                "context_id": context.context_id,
                                "chapter_title": request_data.get("chapter_title", "")[
                                    :100
                                ],
                            }
                        )
                        result = await self.agent.invoke(request_data, context.context_id)
                        span.update(
                            metadata={
                                "content_length": len(result.get("content", "")),
                                "completed": True,
                            }
                        )
                        logger.info(
                            f"[Langfuse] Chapter writing traced: {len(result.get('content', ''))} chars"
                        )
                    except Exception as span_error:
                        span.update(
                            metadata={
                                "completed": False,
                                "error": str(span_error),
                                "error_type": type(span_error).__name__,
                            }
                        )
                        raise
            else:
                result = await self.agent.invoke(request_data, context.context_id)
                logger.info(
                    f"Chapter writing completed: {len(result.get('content', ''))} chars"
                )
        except Exception as e:
            logger.error(f"Error invoking chapter writer agent: {e}", exc_info=True)
            raise ServerError(error=InvalidParamsError(message=f"Error writing chapter: {e}")) from e
        finally:
            # Flush Langfuse to ensure data is sent
            if langfuse:
                try:
                    langfuse.flush()
                    logger.debug("[Langfuse] Trace data flushed")
                except Exception as flush_error:
                    logger.warning(f"[Langfuse] Failed to flush: {flush_error}")

        # Step 4: Convert result to A2A format
        # Serialize chapter to JSON
        chapter_json = json.dumps(
            {"title": result.get("title", ""), "content": result.get("content", "")},
            indent=2,
            ensure_ascii=False,
        )

        parts = [Part(root=TextPart(text=chapter_json))]

        # Step 5: Send completion event with artifact
        await event_queue.enqueue_event(
            completed_task(
                context.task_id,
                context.context_id,
                artifacts=[new_artifact(parts, f"chapter_{context.task_id}")],
                history=[context.message],
            )
        )
        logger.info(f"Chapter result sent for task {context.task_id}")

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        """Handle task cancellation.

        CrewAI doesn't support cancellation, so we raise an error.
        """
        logger.warning(
            f"Cancellation requested for task {context.task_id}, but not supported"
        )
        raise ServerError(error=UnsupportedOperationError())

    def _validate_request(self, context: RequestContext) -> str | None:
        """Validate the incoming request.

        Args:
            context: The request context to validate

        Returns:
            Error message if invalid, None if valid
        """
        # Check if input is empty
        user_input = context.get_user_input()
        if not user_input or not user_input.strip():
            return "Empty input received"

        return None

    def _extract_request_data(self, context: RequestContext) -> dict[str, Any]:
        """Extract request data from the request context.

        Expected format:
        {
            "chapter_title": "Chapter title",
            "chapter_description": "Chapter description",
            "topic": "Book topic",
            "goal": "Book goal",
            "book_outline": [...]  // Optional
        }

        Args:
            context: The request context

        Returns:
            Dictionary with request data

        Raises:
            ValueError: If data format is invalid
        """
        user_input = context.get_user_input().strip()

        # Try to parse as JSON
        try:
            data = json.loads(user_input)

            # Validate required fields
            required_fields = ["chapter_title", "chapter_description"]
            missing_fields = [field for field in required_fields if field not in data]

            if missing_fields:
                raise ValueError(
                    f"Missing required fields: {', '.join(missing_fields)}"
                )

            return data
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON format: {e}")
