"""Outline Generator Agent Executor - Layer 2: A2A Protocol Bridge

This module translates between A2A RequestContext and AutoGen format.
"""

import json
import logging
import os
from typing import Any

from a2a.server.agent_execution import AgentExecutor, RequestContext
from langfuse import Langfuse
from opentelemetry import trace
from opentelemetry import context as otel_context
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

from .agent import OutlineAgent

logger = logging.getLogger(__name__)

# Initialize Langfuse client
try:
    langfuse = Langfuse(
        secret_key=os.environ.get("LANGFUSE_SECRET_KEY"),
        public_key=os.environ.get("LANGFUSE_PUBLIC_KEY"),
        host=os.environ.get("LANGFUSE_HOST", "http://localhost:3000"),
    )
    
    # Optional: OpenLit instrumentation for AutoGen
    try:
        import openlit
        openlit.init(tracer=langfuse._otel_tracer, disable_batch=True)
        logger.info("[Langfuse] OpenLit instrumentation initialized for AutoGen")
    except ImportError:
        logger.warning("[Langfuse] OpenLit not available, AutoGen tracing may be limited")
    except Exception as e:
        logger.warning(f"[Langfuse] Failed to initialize OpenLit: {e}")
    
    logger.info("[Langfuse] Outline Generator Executor client initialized")
except Exception as e:
    logger.warning(f"[Langfuse] Failed to initialize: {e}")
    langfuse = None


class OutlineGeneratorExecutor(AgentExecutor):
    """Executor that handles A2A protocol interactions for Outline Generator."""
    
    def __init__(self) -> None:
        """Initialize the executor with Outline Generator agent."""
        self.agent = OutlineAgent()
        logger.info("OutlineGeneratorExecutor initialized")
    
    async def execute(
        self,
        context: RequestContext,
        event_queue: EventQueue,
    ) -> None:
        """Execute the outline generation task.
        
        This method is called by the A2A server when a task is received.
        
        Args:
            context: Contains the incoming message and session information
            event_queue: Queue for sending events back to the client
        """
        logger.info(f"Received outline request: task_id={context.task_id}, context_id={context.context_id}")
        
        # Step 1: Validate the request
        error = self._validate_request(context)
        if error:
            logger.error(f"Request validation failed: {error}")
            raise ServerError(error=InvalidParamsError(message=error))
        
        # Step 2: Extract request data from the A2A message
        try:
            request_data = self._extract_request_data(context)
            logger.info(f"Processing outline request for topic: {request_data.get('topic', '')[:50]}...")
        except Exception as e:
            logger.error(f"Error extracting request data: {e}")
            raise ServerError(
                error=InvalidParamsError(message=f"Invalid request data format: {e}")
            )
        
        # Step 3: Invoke the Outline Generator agent (AutoGen) with tracing
        try:
            if langfuse:
                with langfuse.start_as_current_span(name="outline_generator_autogen_execution") as span:
                    # Add initial metadata
                    span.update(
                        metadata={
                            "task_id": context.task_id,
                            "context_id": context.context_id,
                            "topic": request_data.get("topic", "")[:100],
                            "goal": request_data.get("goal", "")[:100],
                        }
                    )
                    
                    try:
                        # Execute agent
                        result = await self.agent.invoke(request_data, context.context_id)
                        
                        # Update with success metadata
                        span.update(
                            metadata={
                                "status": "success",
                                "chapters_count": len(result.get("chapters", [])),
                                "completed": True
                            }
                        )
                        logger.info(f"[Langfuse] AutoGen outline generation traced: {len(result.get('chapters', []))} chapters")
                    except Exception as e:
                        # Capture error in span metadata
                        span.update(
                            metadata={
                                "status": "error",
                                "error_type": type(e).__name__,
                                "error_message": str(e),
                                "completed": False,
                            }
                        )
                        raise
            else:
                result = await self.agent.invoke(request_data, context.context_id)
                logger.info(f"Outline generation completed: {len(result.get('chapters', []))} chapters")
        except Exception as e:
            logger.error(f"Error invoking outline generator agent (AutoGen): {e}", exc_info=True)
            raise ServerError(
                error=ValueError(f"Error generating outline: {e}")
            ) from e
        finally:
            # Flush Langfuse to ensure data is sent
            if langfuse:
                try:
                    langfuse.flush()
                    logger.debug("[Langfuse] Trace data flushed")
                except Exception as flush_error:
                    logger.warning(f"[Langfuse] Failed to flush: {flush_error}")
        
        # Step 4: Convert result to A2A format
        # Serialize chapters to JSON (chapters are already dicts from agent.py)
        chapters_json = json.dumps(result, indent=2, ensure_ascii=False)
        
        parts = [Part(root=TextPart(text=chapters_json))]
        
        # Step 5: Send completion event with artifact
        await event_queue.enqueue_event(
            completed_task(
                context.task_id,
                context.context_id,
                artifacts=[new_artifact(parts, f'outline_{context.task_id}')],
                history=[context.message],
            )
        )
        logger.info(f"Outline result sent for task {context.task_id}")
    
    async def cancel(
        self, 
        context: RequestContext, 
        event_queue: EventQueue
    ) -> None:
        """Handle task cancellation.
        
        AutoGen doesn't support cancellation, so we raise an error.
        """
        logger.warning(f"Cancellation requested for task {context.task_id}, but not supported")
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
            "topic": "Book topic description",
            "goal": "Book goal and target audience"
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
            required_fields = ["topic", "goal"]
            missing_fields = [field for field in required_fields if field not in data]
            
            if missing_fields:
                raise ValueError(f"Missing required fields: {', '.join(missing_fields)}")
            
            return data
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON format: {e}")
