"""Job Analysis Agent Executor - Layer 2: A2A Protocol Bridge

This module implements the AgentExecutor interface to bridge between
A2A protocol and the business logic layer.
"""

import json
import logging
import os
from typing import Any, Dict

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.types import Part, TextPart
from a2a.utils import completed_task, new_artifact
from langfuse import Langfuse
from openinference.instrumentation.langchain import LangChainInstrumentor
from openinference.instrumentation.litellm import LiteLLMInstrumentor

from .agent import JobAnalysisAgent
from shared.trace_io import record_span_io

logger = logging.getLogger(__name__)

# Initialize Langfuse client
try:
    langfuse = Langfuse(
        secret_key=os.environ.get("LANGFUSE_SECRET_KEY"),
        public_key=os.environ.get("LANGFUSE_PUBLIC_KEY"),
        host=os.environ.get("LANGFUSE_HOST", "http://localhost:3001"),
    )
    # Enable auto-instrumentation for LangChain and LiteLLM
    try:
        LangChainInstrumentor().instrument()
        logger.info("[Langfuse] LangChain instrumentation enabled")
    except ImportError:
        logger.debug("[Langfuse] LangChain instrumentation not available")
    
    # Optional: LiteLLM instrumentation
    try:
        LiteLLMInstrumentor().instrument()
        logger.info("[Langfuse] LiteLLM instrumentation enabled")
    except ImportError:
        logger.debug("[Langfuse] LiteLLM instrumentation not available")
    
    logger.info("[Langfuse] Job Analysis Executor initialized with instrumentation")
except Exception as e:
    logger.warning(f"[Langfuse] Failed to initialize: {e}")
    langfuse = None


class JobAnalysisExecutor(AgentExecutor):
    """A2A Executor for Job Analysis Agent
    
    Handles JSONRPC requests and bridges to JobAnalysisAgent.
    """
    
    def __init__(self):
        """Initialize the executor"""
        self.agent = JobAnalysisAgent()
        logger.info("JobAnalysisExecutor initialized")
    
    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        """Execute job analysis request
        
        Args:
            context: Request context containing user input
            event_queue: Queue for sending response events
        """
        try:
            # 1. Extract input data from JSONRPC request
            user_input = context.get_user_input()
            logger.info(f"Received request - Task ID: {context.task_id}")
            
            # Parse input JSON
            try:
                inputs = json.loads(user_input)
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse input JSON: {e}")
                raise ValueError(f"Invalid JSON input: {e}")
            
            logger.info(f"Analyzing job: {inputs.get('job_title', 'Unknown')}")
            
            # 2. Call business logic with tracing
            try:
                if langfuse:
                    with langfuse.start_as_current_span(name="job_analysis") as span:
                        try:
                            span.update(metadata={
                                "task_id": context.task_id,
                                "context_id": context.context_id,
                                "job_title": inputs.get("job_title"),
                                "company_name": inputs.get("company_name")
                            })
                            result = await self.agent.invoke(inputs)
                            span.update(metadata={"completed": True})
                            record_span_io(span, input_data=user_input, output_data=result)
                            logger.info("[Langfuse] Job analysis traced successfully")
                        except Exception as span_error:
                            span.update(metadata={
                                "completed": False,
                                "error": str(span_error),
                                "error_type": type(span_error).__name__
                            })
                            raise
                else:
                    result = await self.agent.invoke(inputs)
            finally:
                # Flush Langfuse to ensure data is sent
                if langfuse:
                    try:
                        langfuse.flush()
                        logger.debug("[Langfuse] Trace data flushed")
                    except Exception as flush_error:
                        logger.warning(f"[Langfuse] Failed to flush: {flush_error}")
            
            # 3. Format result as JSON string
            # The result is already a formatted string from the crew
            result_json = json.dumps({
                "analysis": result,
                "job_title": inputs.get("job_title"),
                "company_name": inputs.get("company_name")
            }, ensure_ascii=False)
            
            logger.info("Job analysis completed successfully")
            
            # 4. Send response via event queue
            await event_queue.enqueue_event(
                completed_task(
                    context.task_id,
                    context.context_id,
                    artifacts=[
                        new_artifact(
                            [Part(root=TextPart(text=result_json))],
                            f'job_analysis_{context.task_id}'
                        )
                    ]
                )
            )
            
        except Exception as e:
            logger.error(f"Job analysis failed: {e}", exc_info=True)
            # Re-raise to let DefaultRequestHandler handle error response
            raise
    
    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        """Handle cancellation request
        
        Args:
            context: Request context
            event_queue: Event queue
        """
        logger.warning("Cancellation not supported for Job Analysis")
        raise Exception('Cancellation not supported for Job Analysis tasks')
