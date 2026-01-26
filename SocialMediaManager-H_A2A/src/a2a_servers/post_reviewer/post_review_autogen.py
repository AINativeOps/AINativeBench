"""Post Review AutoGen Implementation"""

import asyncio
import json
import logging
import os
import re
from pathlib import Path
from typing import List, Optional, Any

import yaml
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.messages import TextMessage
from autogen_ext.models.openai import OpenAIChatCompletionClient
from autogen_core.models import CreateResult
from autogen_ext.models.openai._openai_client import ModelInfo
from autogen_core.model_context import BufferedChatCompletionContext
from autogen_core.memory import MemoryContent, MemoryMimeType
from autogen_ext.memory.chromadb import ChromaDBVectorMemory, PersistentChromaDBVectorMemoryConfig
from autogen_ext.tools.mcp import mcp_server_tools, SseServerParams
from dotenv import load_dotenv
from langfuse import Langfuse
from pydantic import BaseModel, ValidationError

from ..autogen_memory_tracing import create_traced_memory

logger = logging.getLogger(__name__)
load_dotenv()

# Initialize Langfuse client for memory tracing
_langfuse_client = None
try:
    _langfuse_client = Langfuse(
        secret_key=os.environ.get("LANGFUSE_SECRET_KEY"),
        public_key=os.environ.get("LANGFUSE_PUBLIC_KEY"),
        host=os.environ.get("LANGFUSE_HOST", "http://localhost:3000"),
    )
    logger.info("[Langfuse] AutoGen memory tracing client initialized")
except Exception as e:
    logger.warning(f"[Langfuse] Failed to initialize for memory tracing: {e}")
    _langfuse_client = None


# ============ Project Root & Long-term Memory Utilities ============

def get_project_root(start: Path | None = None) -> Path:
    """Locate project root by searching for marker files.
    
    Args:
        start: Starting path for search (defaults to current file)
        
    Returns:
        Path to project root directory
    """
    start = start or Path(__file__).resolve()
    p = start if start.is_dir() else start.parent
    markers = ("pyproject.toml", ".git", "requirements.txt")
    for parent in [p, *p.parents]:
        if any((parent / m).exists() for m in markers):
            return parent
    return p


def get_chroma_persistence_path() -> Path:
    """Get the ChromaDB persistence path under project root.
    
    Returns:
        Path to .autogen/chroma directory (created if not exists)
    """
    root = get_project_root()
    path = root / ".autogen" / "chroma"
    path.mkdir(parents=True, exist_ok=True)
    return path


# Module-level cache for long-term memory singleton
_long_term_memory_base: ChromaDBVectorMemory | None = None
_long_term_memory_traced: Any = None
_long_term_memory_initialized: bool = False


async def get_long_term_memory(agent_name: str = "x_post_verifier") -> Any:
    """Get or create the shared long-term memory instance.
    
    This ensures all test cases share the same ChromaDB collection.
    Memory is only cleared if AUTOGEN_MEMORY_CLEAR=1 environment variable is set.
    
    Returns:
        ChromaDBVectorMemory instance (singleton)
    """
    global _long_term_memory_base, _long_term_memory_traced, _long_term_memory_initialized
    
    if _long_term_memory_base is None:
        persistence_path = str(get_chroma_persistence_path())
        logger.info(f"Initializing long-term memory at: {persistence_path}")
        
        _long_term_memory_base = ChromaDBVectorMemory(
            config=PersistentChromaDBVectorMemoryConfig(
                collection_name="project_long_term_memory",
                persistence_path=persistence_path,
                k=5,
                score_threshold=0.4,
            )
        )
        
        # Only clear memory if explicitly requested via environment variable
        if os.getenv("AUTOGEN_MEMORY_CLEAR", "0") == "1":
            logger.info("AUTOGEN_MEMORY_CLEAR=1 detected, clearing long-term memory")
            await _long_term_memory_base.clear()

        _long_term_memory_traced = create_traced_memory(
            base_memory=_long_term_memory_base,
            langfuse_client=_langfuse_client,
            agent_name=agent_name,
            memory_type="chromadb",
        )
        
        _long_term_memory_initialized = True
        logger.info(
            f"Long-term memory initialized with Langfuse tracing (agent={agent_name})"
        )
    
    return _long_term_memory_traced


async def close_long_term_memory() -> None:
    """Close the long-term memory instance and release resources."""
    global _long_term_memory_base, _long_term_memory_traced, _long_term_memory_initialized
    
    if _long_term_memory_base is not None:
        try:
            await _long_term_memory_base.close()
            logger.info("Long-term memory closed successfully")
        except Exception as e:
            logger.warning(f"Error closing long-term memory: {e}")
        finally:
            _long_term_memory_base = None
            _long_term_memory_traced = None
            _long_term_memory_initialized = False


class ToolCallFormatFixerClient:
    """Wrapper that fixes non-standard function calling formats (e.g., GPT-5)"""
    
    def __init__(self, base_client):
        self._client = base_client
        # Monkey-patch - must handle async properly
        self._original_create = self._client._client.chat.completions.create
        # Use async lambda for async client
        self._client._client.chat.completions.create = lambda *args, **kwargs: self._wrapped_create(*args, **kwargs)
        
    async def _wrapped_create(self, *args, **kwargs):
        """Wrap OpenAI create() to fix response format (async version)"""
        from opentelemetry import trace
        from opentelemetry.trace import Status, StatusCode
        import json as json_lib
        
        tracer = trace.get_tracer(__name__)
        
        # Extract messages and parameters from kwargs
        messages = kwargs.get('messages', [])
        model_name = kwargs.get('model', 'unknown')
        temperature = kwargs.get('temperature')
        
        # Build OpenInference-style attributes
        span_attributes = {
            "openinference.span.kind": "LLM",
            "llm.model_name": model_name,
            "llm.provider": "openai",
            "input.mime_type": "application/json",
        }
        
        # Add input messages as structured attributes
        if messages:
            span_attributes["input.value"] = json_lib.dumps({"messages": messages})
            for idx, msg in enumerate(messages):
                role = msg.get('role', 'unknown')
                content = msg.get('content', '')
                span_attributes[f"llm.input_messages.{idx}.message.role"] = role
                span_attributes[f"llm.input_messages.{idx}.message.content"] = content
        
        # Add invocation parameters
        invocation_params = {
            "model": model_name,
            "stream": kwargs.get('stream', False),
        }
        if temperature is not None:
            invocation_params["temperature"] = temperature
        if 'stop' in kwargs:
            invocation_params["stop"] = kwargs['stop']
        span_attributes["llm.invocation_parameters"] = json_lib.dumps(invocation_params)
        
        # Create span with OpenInference format
        with tracer.start_as_current_span(
            "completion",
            kind=trace.SpanKind.CLIENT,
            attributes=span_attributes
        ) as span:
            try:
                # Call original (await since it's async)
                response = await self._original_create(*args, **kwargs)
                
                # Record token usage (OpenInference format)
                if hasattr(response, 'usage') and response.usage:
                    usage = response.usage
                    span.set_attribute("llm.token_count.prompt", usage.prompt_tokens)
                    span.set_attribute("llm.token_count.completion", usage.completion_tokens)
                    span.set_attribute("llm.token_count.total", usage.total_tokens)
                    
                    # Add detailed token info if available
                    if hasattr(usage, 'prompt_tokens_details') and usage.prompt_tokens_details:
                        details = usage.prompt_tokens_details
                        if hasattr(details, 'cached_tokens'):
                            span.set_attribute("llm.token_count.prompt_details.cache_read", details.cached_tokens)
                        if hasattr(details, 'audio_tokens'):
                            span.set_attribute("llm.token_count.prompt_details.audio", details.audio_tokens)
                    
                    if hasattr(usage, 'completion_tokens_details') and usage.completion_tokens_details:
                        details = usage.completion_tokens_details
                        if hasattr(details, 'reasoning_tokens'):
                            span.set_attribute("llm.token_count.completion_details.reasoning", details.reasoning_tokens)
                        if hasattr(details, 'audio_tokens'):
                            span.set_attribute("llm.token_count.completion_details.audio", details.audio_tokens)
                
                # Record output messages
                if hasattr(response, 'choices') and response.choices:
                    choice = response.choices[0]
                    msg = choice.message
                    
                    # Set output value and message attributes
                    if hasattr(msg, 'content') and msg.content:
                        span.set_attribute("output.value", msg.content)
                        span.set_attribute("llm.output_messages.0.message.role", msg.role)
                        span.set_attribute("llm.output_messages.0.message.content", msg.content)
                    
                    # Fix non-standard format if needed
                    if hasattr(msg, 'content') and msg.content and isinstance(msg.content, str):
                        if not msg.tool_calls:
                            tool_calls = self._parse_tool_calls(msg.content)
                            if tool_calls:
                                logger.info(f"✅ Fixed {len(tool_calls)} tool calls from GPT-5 format")
                                msg.tool_calls = tool_calls
                                span.set_attribute("autogen.format_fixed", True)
                                span.set_attribute("autogen.tool_calls_count", len(tool_calls))
                
                span.set_status(Status(StatusCode.OK))
                return response
                
            except Exception as e:
                span.set_status(Status(StatusCode.ERROR, str(e)))
                span.record_exception(e)
                raise
    
    def _parse_tool_calls(self, content: str):
        """Parse tool calls from JSON content"""
        from openai.types.chat.chat_completion_message_tool_call import ChatCompletionMessageToolCall, Function
        
        tool_calls = []
        try:
            lines = [line.strip() for line in content.split('\n') if line.strip()]
            for line in lines:
                try:
                    data = json.loads(line)
                    if 'name' in data and 'arguments' in data:
                        tool_name = data['name'].replace('functions.', '')
                        args = data['arguments']
                        if isinstance(args, dict):
                            args = json.dumps(args)
                        
                        tool_calls.append(
                            ChatCompletionMessageToolCall(
                                id=f'call_{len(tool_calls)}',
                                type='function',
                                function=Function(name=tool_name, arguments=args)
                            )
                        )
                except (json.JSONDecodeError, KeyError):
                    continue
        except Exception as e:
            logger.debug(f"Parse tool calls failed: {e}")
        
        return tool_calls if tool_calls else None
    
    def __getattr__(self, name):
        return getattr(self._client, name)


class XPostVerification(BaseModel):
    """Pydantic model for X Post verification results"""

    valid: bool
    feedback: Optional[str] = None


class PostReviewAutogen:
    """AutoGen-based Post Review implementation"""

    def __init__(self):
        """Initialize the AutoGen post reviewer"""
        # Load YAML configuration files
        config_dir = Path(__file__).parent / "config"
        with open(config_dir / "agents.yaml", "r") as f:
            self.agents_config = yaml.safe_load(f)
        with open(config_dir / "tasks.yaml", "r") as f:
            self.tasks_config = yaml.safe_load(f)

        # Process model name: remove "openai/" prefix if present
        model_name = os.environ.get("MODEL_NAME", "gpt-4o-mini")
        if "/" in model_name:
            actual_model_name = model_name.split("/", 1)[1]
        else:
            actual_model_name = model_name

        # Provide model_info unconditionally (simplest solution for compatibility)
        model_info = ModelInfo(
            vision=False,
            function_calling=True,
            json_output=True,
            structured_output=False,
            family="unknown",
        )

        # Initialize OpenAI client with processed model name and model_info
        base_client = OpenAIChatCompletionClient(
            model=actual_model_name,
            api_key=os.environ.get("OPENAI_API_KEY"),
            base_url=os.environ.get("OPENAI_API_BASE", "https://api.openai.com/v1"),
            temperature=float(os.environ.get("TEMPERATURE", "0.1")),
            model_info=model_info,
        )
        
        # Wrap with format fixer for non-standard models
        self.model_client = ToolCallFormatFixerClient(base_client)

        # MCP server configuration
        self.mcp_server_url = os.environ.get(
            "MCP_SERVER_URL", "http://127.0.0.1:8150/sse"
        )

        # Agent instance (lazy initialization)
        self._verifier_agent = None
        self._long_term_memory = None
        
        # Get max_iter from config (used for tool call monitoring)
        agent_config = self.agents_config["x_post_verifier"]
        self.max_iter = agent_config.get("max_iter", 10)

        logger.info(f"PostReviewAutogen initialized with max_iter={self.max_iter}")

    async def _create_verifier_agent(self) -> AssistantAgent:
        """Create the X post verifier agent with validation tools"""
        agent_config = self.agents_config["x_post_verifier"]

        # Build system message from config
        system_message = f"""{agent_config['role']}

Goal: {agent_config['goal']}

Backstory: {agent_config['backstory']}

IMPORTANT: You must use ALL available validation tools to thoroughly check the post.
Base your decision on tool results, not assumptions."""

        # Load validation tools asynchronously
        tools = await self._create_validation_tools()

        # Get long-term memory (shared singleton)
        if self._long_term_memory is None:
            self._long_term_memory = await get_long_term_memory(
                agent_name="x_post_verifier"
            )

        # Create AssistantAgent with max_tool_iterations (AutoGen native parameter)
        # + short-term and long-term memory
        agent = AssistantAgent(
            name="x_post_verifier",
            model_client=self.model_client,
            tools=tools,
            system_message=system_message,
            description=agent_config["role"],
            max_tool_iterations=self.max_iter,  # AutoGen native iteration limit!
            model_context=BufferedChatCompletionContext(buffer_size=30),  # Short-term memory
            memory=[self._long_term_memory],  # Long-term memory
        )

        logger.info(f"Created verifier agent with {len(tools)} tools, max_tool_iterations={self.max_iter}, short-term buffer=30, long-term memory enabled")
        return agent

    async def _create_validation_tools(self) -> List:
        """Load validation tools from MCP server"""
        try:
            # Create SSE server parameters
            server_params = SseServerParams(
                url=self.mcp_server_url,
                timeout=30,
                sse_read_timeout=300,
            )

            # Asynchronously get all tools
            logger.info(f"Loading tools from MCP server: {self.mcp_server_url}")
            all_tools = await mcp_server_tools(server_params)

            # Filter for verification tools
            allowed_tools = [
                "character_counter_tool",
                "emoji_detector_tool",
                "post_structure_validator",
                "shakespearean_style_detector",
                "tone_analyzer",
            ]

            filtered_tools = [tool for tool in all_tools if tool.name in allowed_tools]

            logger.info(
                f"Loaded {len(filtered_tools)} validation tools: {[t.name for t in filtered_tools]}"
            )
            return filtered_tools

        except Exception as e:
            logger.error(f"Error loading MCP tools: {e}")
            return []
    
    
    def _count_tool_calls(self, messages: list) -> int:
        """Count the number of tool calls in message history
        
        This is used for monitoring and logging purposes.
        AutoGen enforces limits via max_tool_iterations, this is just for logging.
        """
        tool_call_count = 0
        for msg in messages:
            # Check by type name instead of isinstance (compatible with different AutoGen versions)
            if type(msg).__name__ == 'ToolCallMessage':
                # Each ToolCallMessage may contain multiple tool calls
                if hasattr(msg, 'content') and isinstance(msg.content, list):
                    tool_call_count += len(msg.content)
                else:
                    tool_call_count += 1
        return tool_call_count

    async def kickoff(self, x_post: str) -> XPostVerification:
        """Execute post review and return verification result

        Args:
            x_post: The X post content to verify

        Returns:
            XPostVerification with valid status and feedback
            
        Note:
            Uses AutoGen's native max_tool_iterations to limit tool calls.
        """
        # Create agent if not already created
        if self._verifier_agent is None:
            self._verifier_agent = await self._create_verifier_agent()

        # Build verification task from config
        task_config = self.tasks_config["verify_x_post"]
        verification_task = task_config["description"].format(x_post=x_post)

        logger.info(f"Executing post verification task (max_tool_iterations={self.max_iter})")

        try:
            # Run agent with AutoGen's native max_tool_iterations enforcement
            result = await self._verifier_agent.run(task=verification_task)
            
            # Log tool call count for monitoring
            tool_call_count = self._count_tool_calls(result.messages)
            logger.info(f"Verification completed with {tool_call_count} tool calls (max_tool_iterations={self.max_iter})")

            # Parse the verification result
            verification = self._parse_verification_result(result)

            if self._long_term_memory and x_post:
                try:
                    feedback_text = verification.feedback or ""
                    verification_memory = MemoryContent(
                        content=(
                            f"[Post Verification] Valid={verification.valid}\n"
                            f"Post: {x_post[:1000]}\n"
                            f"Feedback: {feedback_text[:2000]}"
                        ),
                        mime_type=MemoryMimeType.TEXT,
                        metadata={
                            "type": "post_verification",
                            "valid": bool(verification.valid),
                        },
                    )
                    await self._long_term_memory.add(verification_memory)
                    logger.info("Saved verification result to long-term memory")
                except Exception as e:
                    logger.warning(f"Failed to save verification to memory: {e}")

            logger.info(f"Verification complete: valid={verification.valid}")
            return verification
            
        except Exception as e:
            logger.error(f"Verification failed: {e}", exc_info=True)
            return XPostVerification(
                valid=False,
                feedback=f"Verification failed with error: {str(e)}"
            )

    def _parse_verification_result(self, result) -> XPostVerification:
        """Parse verification result from agent messages

        Supports multiple formats:
        1. JSON in markdown code block: ```json {...} ```
        2. Direct JSON object: {...}
        3. Plain text with valid/invalid indicators
        """
        # Iterate through messages in reverse (most recent first)
        for msg in reversed(result.messages):
            if isinstance(msg, TextMessage):
                content = msg.content

                # Method 1: Extract JSON from markdown code block
                json_match = re.search(
                    r"```(?:json)?\s*(\{[^`]+\})\s*```", content, re.DOTALL
                )
                if json_match:
                    json_str = json_match.group(1)
                else:
                    # Method 2: Direct JSON object search
                    json_match = re.search(
                        r'\{[^}]*"valid"[^}]*:[^}]*(?:true|false)[^}]*\}',
                        content,
                        re.DOTALL | re.IGNORECASE,
                    )
                    if json_match:
                        json_str = json_match.group(0)
                    else:
                        json_str = content

                # Try to parse as JSON
                try:
                    data = json.loads(json_str)

                    # Extract valid and feedback fields
                    valid = data.get("valid", False)
                    if isinstance(valid, str):
                        valid = valid.lower() in ["true", "yes", "pass", "passed"]

                    feedback = data.get("feedback", "") or data.get("Feedback", "")

                    return XPostVerification(
                        valid=bool(valid), feedback=str(feedback) if feedback else None
                    )

                except (json.JSONDecodeError, ValidationError) as e:
                    logger.debug(f"Failed to parse as JSON: {e}, trying text parsing")

                    # Method 3: Plain text parsing
                    # Look for valid/invalid indicators
                    content_lower = content.lower()

                    # Check for explicit valid/invalid statements
                    if "valid: true" in content_lower or "pass: true" in content_lower:
                        return XPostVerification(valid=True, feedback=None)

                    if (
                        "valid: false" in content_lower
                        or "pass: false" in content_lower
                    ):
                        # Extract feedback from the content
                        feedback_match = re.search(
                            r"feedback:\s*(.+)", content, re.IGNORECASE | re.DOTALL
                        )
                        feedback = (
                            feedback_match.group(1).strip()
                            if feedback_match
                            else content
                        )
                        return XPostVerification(valid=False, feedback=feedback)

                    # Check for keywords indicating failure
                    failure_keywords = [
                        "invalid",
                        "failed",
                        "does not meet",
                        "criteria not met",
                        "issue",
                    ]
                    if any(keyword in content_lower for keyword in failure_keywords):
                        return XPostVerification(valid=False, feedback=content)

                    # Check for keywords indicating success
                    success_keywords = [
                        "valid",
                        "passed",
                        "meets all criteria",
                        "approved",
                    ]
                    if any(keyword in content_lower for keyword in success_keywords):
                        return XPostVerification(valid=True, feedback=None)

        # Fallback: return negative result with agent output
        logger.warning("Could not parse verification result, returning negative")
        fallback_feedback = "Verification failed: Unable to parse agent response"
        if result.messages:
            last_msg = result.messages[-1]
            if isinstance(last_msg, TextMessage):
                fallback_feedback = (
                    f"Review inconclusive. Agent response: {last_msg.content[:200]}"
                )

        return XPostVerification(valid=False, feedback=fallback_feedback)

    async def stop(self) -> None:
        """Clean up resources"""
        try:
            if self.model_client:
                await self.model_client.close()
                logger.info("AutoGen model client closed")
        except Exception as e:
            logger.warning(f"Error during cleanup: {e}")
        
        # Close long-term memory (module-level singleton)
        await close_long_term_memory()
