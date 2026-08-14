"""SQL Generation Agent Executor - Layer 2: A2A Protocol Bridge

This module translates between A2A RequestContext and CrewAI format.
"""

import json
import logging
import os
import sys
from pathlib import Path
from typing import Any

# Add src directory to Python path
current_dir = Path(__file__).parent.parent.parent
if str(current_dir) not in sys.path:
    sys.path.insert(0, str(current_dir))

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.types import (
    InternalError,
    InvalidParamsError,
    Part,
    TextPart,
    UnsupportedOperationError,
)
from a2a.utils import completed_task, new_artifact
from a2a.utils.errors import ServerError

from openinference.instrumentation.crewai import CrewAIInstrumentor
from openinference.instrumentation.litellm import LiteLLMInstrumentor

from .agent import SQLGenerationAgent
from langfuse import Langfuse
from shared.trace_io import record_span_io

logger = logging.getLogger(__name__)

def _get_otel_trace_context():
    """Extract OpenTelemetry trace context for Langfuse."""
    try:
        from opentelemetry import trace
        span = trace.get_current_span()
        ctx = span.get_span_context()
        if not ctx or not ctx.is_valid:
            return None
        return {"trace_id": format(ctx.trace_id, "032x"), "parent_span_id": format(ctx.span_id, "016x")}
    except Exception:
        return None

# Initialize Langfuse client and instrumentation
try:
    langfuse = Langfuse(
        secret_key=os.environ.get("LANGFUSE_SECRET_KEY"),
        public_key=os.environ.get("LANGFUSE_PUBLIC_KEY"),
        host=os.environ.get("LANGFUSE_HOST", "http://localhost:3000"),
    )
    # Enable auto-instrumentation for CrewAI and LiteLLM
    CrewAIInstrumentor().instrument(skip_dep_check=True)
    LiteLLMInstrumentor().instrument()
    logger.info("[Langfuse] SQL Generation Executor initialized with instrumentation")
except Exception as e:
    logger.warning(f"[Langfuse] Failed to initialize: {e}")
    langfuse = None


class SQLGenerationExecutor(AgentExecutor):
    """Executor for SQL Generation agent."""
    
    def __init__(self) -> None:
        self.agent = SQLGenerationAgent()
        logger.info("SQLGenerationExecutor initialized")
    
    async def execute(
        self,
        context: RequestContext,
        event_queue: EventQueue,
    ) -> None:
        """Execute the SQL generation and review task.
        
        Args:
            context: Contains the incoming message and session information
            event_queue: Queue for sending events back to the client
        """
        logger.info(f"Received SQL generation request: task_id={context.task_id}, context_id={context.context_id}")
        
        # Step 1: Validate the request
        error = self._validate_request(context)
        if error:
            logger.error(f"Request validation failed: {error}")
            raise ServerError(error=InvalidParamsError(message=error))
        
        # Step 2: Extract request data from the A2A message
        try:
            request_data = self._extract_request_data(context)
            logger.info(f"Processing SQL generation for: {request_data.get('user_input', '')[:50]}...")
        except Exception as e:
            logger.error(f"Error extracting request data: {e}")
            raise ServerError(
                error=InvalidParamsError(message=f"Invalid request data format: {e}")
            )
        
        # Step 3: Invoke the SQL Generation agent with tracing
        try:
            if langfuse:
                with langfuse.start_as_current_observation(as_type="span", name="sql_generation", trace_context=_get_otel_trace_context()) as span:
                    # Add metadata
                    span.update(
                        metadata={
                            "task_id": context.task_id,
                            "context_id": context.context_id,
                            "user_input": request_data.get("user_input", "")[:100]
                        }
                    )
                    
                    # Call agent (will auto-create child spans)
                    result = await self.agent.invoke(request_data, context.context_id)
                    
                    # Update with result
                    span.update(
                        metadata={
                            "sql_generated": result.get("reviewed_sqlquery", "")[:100],
                            "completed": True
                        }
                    )
                    record_span_io(span, input_data=request_data, output_data=result)
                    logger.info(f"[Langfuse] SQL generation traced")
            else:
                result = await self.agent.invoke(request_data, context.context_id)
                logger.info(f"SQL generation completed")
        except Exception as e:
            logger.error(f"Error invoking SQL generation agent: {e}", exc_info=True)
            raise ServerError(
                error=InternalError(message=f"Error generating SQL: {e}")
            ) from e
        finally:
            # Flush Langfuse data
            if langfuse:
                try:
                    langfuse.flush()
                except Exception as flush_error:
                    logger.warning(f"[Langfuse] Failed to flush: {flush_error}")
        
        # Step 4: Convert result to A2A format
        result_json = json.dumps(result, indent=2, ensure_ascii=False)
        parts = [Part(root=TextPart(text=result_json))]
        
        # Step 5: Send completion event with artifact
        await event_queue.enqueue_event(
            completed_task(
                context.task_id,
                context.context_id,
                artifacts=[new_artifact(parts, f'sql_generation_{context.task_id}')],
                history=[context.message],
            )
        )
        logger.info(f"SQL generation result sent for task {context.task_id}")
    
    async def cancel(
        self, 
        context: RequestContext, 
        event_queue: EventQueue
    ) -> None:
        """Handle task cancellation.
        
        CrewAI doesn't support cancellation, so we raise an error.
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
        user_input = context.get_user_input()
        if not user_input or not user_input.strip():
            return "Empty input received"
        
        return None
    
    def _extract_request_data(self, context: RequestContext) -> dict[str, Any]:
        """Extract request data from the request context.
        
        Expected format:
        {
            "user_input": "natural language query"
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
            return data
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON format: {e}")
