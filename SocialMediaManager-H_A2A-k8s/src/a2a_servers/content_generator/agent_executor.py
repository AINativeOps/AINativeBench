"""Content Generator Agent Executor - A2A Protocol Adapter"""

import json
import logging
import os

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.types import Part, TextPart
from a2a.utils import completed_task, new_artifact
from langfuse import Langfuse
from openinference.instrumentation.crewai import CrewAIInstrumentor
from openinference.instrumentation.litellm import LiteLLMInstrumentor

from .agent import ContentGeneratorAgent
from ..crewai_memory_tracing import setup_memory_tracing
from shared.trace_io import record_span_io

logger = logging.getLogger(__name__)

# Initialize Langfuse client and instrumentation
try:
    langfuse = Langfuse(
        secret_key=os.environ.get("LANGFUSE_SECRET_KEY"),
        public_key=os.environ.get("LANGFUSE_PUBLIC_KEY"),
        host=os.environ.get("LANGFUSE_HOST", "http://localhost:3000"),
    )
    CrewAIInstrumentor().instrument(skip_dep_check=True)
    LiteLLMInstrumentor().instrument()
    setup_memory_tracing(langfuse)
    logger.info("[Langfuse] ContentGeneratorExecutor initialized with instrumentation and memory tracing")
except Exception as e:
    logger.warning(f"[Langfuse] Failed to initialize: {e}")
    langfuse = None


class ContentGeneratorExecutor(AgentExecutor):
    """Executor for ContentGeneratorAgent following A2A protocol."""
    
    def __init__(self):
        self.agent = ContentGeneratorAgent()
        logger.info("ContentGeneratorExecutor initialized")
    
    async def cancel(self) -> None:
        """Cancel the current execution (required by AgentExecutor)."""
        pass
    
    async def execute(
        self,
        context: RequestContext,
        event_queue: EventQueue,
    ) -> None:
        """Execute the agent and send result via event queue."""
        try:
            logger.info(f"Executing ContentGenerator with context_id: {context.context_id}")
            
            # Extract data from request using get_user_input()
            user_input = context.get_user_input()
            input_data = json.loads(user_input)
            
            # Execute agent with tracing
            try:
                if langfuse:
                    with langfuse.start_as_current_span(
                        name="content_generation"
                    ) as span:
                        try:
                            # Add metadata
                            span.update(metadata={
                                "task_id": context.task_id,
                                "context_id": context.context_id,
                                "topic": input_data.get("topic", "")[:100],
                                "has_feedback": bool(input_data.get("feedback", "").strip() and input_data.get("feedback") != "No previous feedback"),
                            })
                            
                            # Execute agent
                            result = await self.agent.invoke(input_data, context.context_id)
                            
                            # Update completion metadata
                            span.update(metadata={
                                "completed": True,
                                "x_post_length": len(result.get("x_post", "")),
                                "has_x_post": "x_post" in result,
                            })
                            logger.info("[Langfuse] Content generation span completed")
                        except Exception as span_error:
                            # Update span with error info before re-raising
                            span.update(metadata={
                                "completed": False,
                                "error": str(span_error),
                                "error_type": type(span_error).__name__,
                            })
                            logger.error(f"[Langfuse] Span error: {span_error}")
                            raise
                else:
                    result = await self.agent.invoke(input_data, context.context_id)
                    
            except Exception as e:
                logger.error(f"Agent execution error: {e}", exc_info=True)
                raise
            finally:
                # Flush trace data (critical for error cases)
                if langfuse:
                    try:
                        langfuse.flush()
                        logger.debug("[Langfuse] Trace data flushed")
                    except Exception as flush_error:
                        logger.warning(f"[Langfuse] Failed to flush trace: {flush_error}")
            
            # Format result as JSON
            result_json = json.dumps(result, ensure_ascii=False)
            
            # Send result via event queue with artifact
            await event_queue.enqueue_event(
                completed_task(
                    context.task_id,
                    context.context_id,
                    artifacts=[new_artifact(
                        [Part(root=TextPart(text=result_json))],
                        f'x_post_{context.task_id}'
                    )]
                )
            )
            
        except Exception as e:
            logger.error(f"ContentGenerator execution failed: {e}", exc_info=True)
            raise

