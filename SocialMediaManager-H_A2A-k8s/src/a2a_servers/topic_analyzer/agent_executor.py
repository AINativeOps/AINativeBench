"""Topic Analyzer Agent Executor - A2A Protocol Adapter"""

import json
import logging
import os

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.types import Part, TextPart
from a2a.utils import completed_task, new_artifact
from langfuse import Langfuse
from openinference.instrumentation.langchain import LangChainInstrumentor
from openinference.instrumentation.litellm import LiteLLMInstrumentor

from .agent import TopicAnalyzerAgent
from shared.trace_io import record_span_io

logger = logging.getLogger(__name__)

# Initialize Langfuse client and instrumentation
try:
    langfuse = Langfuse(
        secret_key=os.environ.get("LANGFUSE_SECRET_KEY"),
        public_key=os.environ.get("LANGFUSE_PUBLIC_KEY"),
        host=os.environ.get("LANGFUSE_HOST", "http://localhost:3000"),
    )
    
    # Try to enable LangChain instrumentation
    try:
        LangChainInstrumentor().instrument()
        logger.info("[Langfuse] LangChain instrumentation enabled")
    except ImportError:
        logger.debug("[Langfuse] LangChain instrumentation not available")
    
    # Enable LiteLLM instrumentation
    LiteLLMInstrumentor().instrument()
    logger.info("[Langfuse] LiteLLM instrumentation enabled")
    
    logger.info("[Langfuse] TopicAnalyzerExecutor initialized with instrumentation")
except Exception as e:
    logger.warning(f"[Langfuse] Failed to initialize: {e}")
    langfuse = None


class TopicAnalyzerExecutor(AgentExecutor):
    """Executor for TopicAnalyzerAgent following A2A protocol."""
    
    def __init__(self):
        self.agent = TopicAnalyzerAgent()
        logger.info("TopicAnalyzerExecutor initialized")
    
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
            logger.info(f"Executing TopicAnalyzer with context_id: {context.context_id}")
            
            # Extract data from request using get_user_input()
            user_input = context.get_user_input()
            input_data = json.loads(user_input)
            
            # Execute agent with tracing
            try:
                if langfuse:
                    with langfuse.start_as_current_span(
                        name="topic_analysis"
                    ) as span:
                        # Add metadata
                        span.update(metadata={
                            "task_id": context.task_id,
                            "context_id": context.context_id,
                            "topic": input_data.get("topic", "")[:100],
                        })
                        
                        # Execute agent
                        result = await self.agent.invoke(input_data, context.context_id)
                        
                        # Update completion metadata
                        span.update(metadata={
                            "completed": True,
                            "has_insights": "insights" in result,
                        })
                        logger.info("[Langfuse] Topic analysis span completed")
                else:
                    result = await self.agent.invoke(input_data, context.context_id)
                    
            except Exception as e:
                logger.error(f"Agent execution error: {e}", exc_info=True)
                raise
            finally:
                # Flush trace data
                if langfuse:
                    langfuse.flush()
            
            # Format result as JSON
            result_json = json.dumps(result, ensure_ascii=False)
            
            # Send result via event queue with artifact
            await event_queue.enqueue_event(
                completed_task(
                    context.task_id,
                    context.context_id,
                    artifacts=[new_artifact(
                        [Part(root=TextPart(text=result_json))],
                        f'topic_analysis_{context.task_id}'
                    )]
                )
            )
            
        except Exception as e:
            logger.error(f"TopicAnalyzer execution failed: {e}", exc_info=True)
            raise

