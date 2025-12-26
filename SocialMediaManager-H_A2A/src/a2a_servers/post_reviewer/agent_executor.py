"""Post Reviewer Agent Executor - A2A Protocol Adapter"""

import json
import logging
import os

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.types import Part, TextPart
from a2a.utils import completed_task, new_artifact
from langfuse import Langfuse

from .agent import PostReviewerAgent

logger = logging.getLogger(__name__)

# Initialize Langfuse client and instrumentation
try:
    langfuse = Langfuse(
        secret_key=os.environ.get("LANGFUSE_SECRET_KEY"),
        public_key=os.environ.get("LANGFUSE_PUBLIC_KEY"),
        host=os.environ.get("LANGFUSE_HOST", "http://localhost:3000"),
    )
    
    # Initialize OpenLit for AutoGen instrumentation
    try:
        import openlit
        openlit.init(tracer=langfuse._otel_tracer, disable_batch=True)
        logger.info("[Langfuse] OpenLit instrumentation initialized for AutoGen")
    except ImportError:
        logger.warning("[Langfuse] OpenLit not available, AutoGen tracing may be limited")
    except Exception as e:
        logger.warning(f"[Langfuse] Failed to initialize OpenLit: {e}")
    
    logger.info("[Langfuse] PostReviewerExecutor initialized with instrumentation")
except Exception as e:
    logger.warning(f"[Langfuse] Failed to initialize: {e}")
    langfuse = None


class PostReviewerExecutor(AgentExecutor):
    """Executor for PostReviewerAgent following A2A protocol."""
    
    def __init__(self):
        self.agent = PostReviewerAgent()
        logger.info("PostReviewerExecutor initialized")
    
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
            logger.info(f"Executing PostReviewer with context_id: {context.context_id}")
            
            # Extract data from request using get_user_input()
            user_input = context.get_user_input()
            input_data = json.loads(user_input)
            
            # Execute agent with tracing
            try:
                if langfuse:
                    with langfuse.start_as_current_span(
                        name="post_reviewer_autogen_execution"
                    ) as span:
                        try:
                            # Add metadata
                            span.update(
                                metadata={
                                    "task_id": context.task_id,
                                    "context_id": context.context_id,
                                    "x_post_length": len(input_data.get("x_post", "")),
                                }
                            )
                            
                            # Invoke agent (AutoGen will auto-trace with OpenLit)
                            result = await self.agent.invoke(input_data, context.context_id)
                            
                            # Update completion status
                            span.update(
                                metadata={
                                    "completed": True,
                                    "valid": result.get("valid", False),
                                    "has_feedback": bool(result.get("feedback", "").strip()),
                                }
                            )
                            logger.info(f"[Langfuse] AutoGen post review traced and completed")
                        except Exception as span_error:
                            # Update span with error info before re-raising
                            span.update(
                                metadata={
                                    "completed": False,
                                    "error": str(span_error),
                                    "error_type": type(span_error).__name__,
                                }
                            )
                            logger.error(f"[Langfuse] Span error: {span_error}")
                            raise
                else:
                    result = await self.agent.invoke(input_data, context.context_id)
                    logger.info(f"Post review completed")
                    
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
                        f'review_{context.task_id}'
                    )]
                )
            )
            
        except Exception as e:
            logger.error(f"PostReviewer execution failed: {e}", exc_info=True)
            raise

