"""Layer 2: Protocol Bridge - A2A Executor for Content Creation"""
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

from .agent import ContentCreationAgent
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
    CrewAIInstrumentor().instrument(skip_dep_check=True)
    LiteLLMInstrumentor().instrument()
    setup_memory_tracing(langfuse)
    logger.info("[Langfuse] Content Creation Executor initialized with instrumentation and memory tracing")
except Exception as e:
    logger.warning(f"[Langfuse] Failed to initialize: {e}")
    langfuse = None


class ContentCreationExecutor(AgentExecutor):
    """A2A Executor that bridges JSONRPC protocol to ContentCreationAgent"""
    
    def __init__(self):
        self.agent = ContentCreationAgent()
    
    async def execute(self, context: RequestContext, event_queue: EventQueue):
        """
        Execute content creation task
        
        Args:
            context: Request context containing user input
            event_queue: Queue for sending events back to client
        """
        logger.info(f"Received request: task_id={context.task_id}, context_id={context.context_id}")
        
        # Extract input data from A2A request
        user_input = context.get_user_input()
        
        # Parse input - expect JSON with required fields
        try:
            input_data = json.loads(user_input)
        except json.JSONDecodeError:
            raise ValueError("Content creation requires JSON input with expanded_idea, template_path, and output_path")
        
        # Extract required fields
        expanded_idea = input_data.get("expanded_idea")
        template_path = input_data.get("template_path")
        output_path = input_data.get("output_path")
        
        if not all([expanded_idea, template_path, output_path]):
            raise ValueError("Missing required fields: expanded_idea, template_path, or output_path")
        
        logger.info(f"Processing content creation: template={template_path}")
        
        # Execute business logic with tracing
        try:
            if langfuse:
                with langfuse.start_as_current_span(
                    name="content_creation"
                ) as span:
                    try:
                        span.update(
                            metadata={
                                "task_id": context.task_id,
                                "context_id": context.context_id,
                                "template_path": template_path,
                                "output_path": output_path,
                            }
                        )
                        
                        result = await self.agent.invoke(
                            expanded_idea=expanded_idea,
                            template_path=template_path,
                            output_path=output_path,
                            session_id=context.context_id
                        )
                        
                        span.update(
                            metadata={
                                "success": result.get("success", False),
                                "completed": True,
                            }
                        )
                        logger.info(f"[Langfuse] Content creation completed: {result.get('success')}")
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
                result = await self.agent.invoke(
                    expanded_idea=expanded_idea,
                    template_path=template_path,
                    output_path=output_path,
                    session_id=context.context_id
                )
                logger.info(f"Content creation completed: {result.get('success')}")
        except Exception as e:
            logger.error(f"Error invoking agent: {e}", exc_info=True)
            raise
        finally:
            if langfuse:
                try:
                    langfuse.flush()
                    logger.debug("[Langfuse] Trace data flushed")
                except Exception as flush_error:
                    logger.warning(f"[Langfuse] Failed to flush: {flush_error}")
        
        # Format result as JSON
        result_json = json.dumps(result)
        
        # Send response via event queue
        await event_queue.enqueue_event(
            completed_task(
                context.task_id,
                context.context_id,
                artifacts=[new_artifact(
                    [Part(root=TextPart(text=result_json))],
                    f'content_creation_{context.task_id}'
                )]
            )
        )
        logger.info(f"Result sent for task {context.task_id}")
    
    async def cancel(self, context: RequestContext, event_queue: EventQueue):
        """Cancel not supported for this agent"""
        raise Exception('Cancel not supported for content creation')
