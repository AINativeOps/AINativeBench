"""Interview Communication AutoGen Implementation

This module implements interview communication using AutoGen framework.
Migrated from CrewAI to AutoGen while maintaining the same functionality.
"""

import os
import logging
import json
from pathlib import Path
from typing import List, Dict, Any

import yaml
from dotenv import load_dotenv
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.messages import (
    TextMessage,
    ToolCallRequestEvent,
    ToolCallExecutionEvent,
)
from autogen_ext.models.openai import OpenAIChatCompletionClient
from autogen_ext.models.openai._openai_client import ModelInfo
from autogen_core.model_context import BufferedChatCompletionContext
from autogen_core.memory import MemoryContent, MemoryMimeType
from autogen_ext.memory.chromadb import ChromaDBVectorMemory, PersistentChromaDBVectorMemoryConfig
from autogen_ext.tools.mcp import mcp_server_tools, SseServerParams
from langfuse import Langfuse
from ..autogen_memory_tracing import create_traced_memory

load_dotenv()
logger = logging.getLogger(__name__)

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


async def get_long_term_memory(agent_name: str = "interview_coordinator") -> Any:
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
    """Wrapper client to fix non-standard tool call formats (e.g., GPT-5) and add tracing.

    Handles models that return tool calls in content field as JSON strings instead of
    standard tool_calls field. Also adds OpenTelemetry tracing for LLM calls.
    """

    def __init__(self, base_client):
        """Initialize wrapper with base OpenAI client.

        Args:
            base_client: OpenAIChatCompletionClient instance to wrap
        """
        self._client = base_client
        # Save original create method
        self._original_create = self._client._client.chat.completions.create
        # Replace with wrapped method
        self._client._client.chat.completions.create = (
            lambda *args, **kwargs: self._wrapped_create(*args, **kwargs)
        )

    async def _wrapped_create(self, *args, **kwargs):
        """Wrapped create() method with format fixing and OpenTelemetry tracing."""
        from opentelemetry import trace
        from opentelemetry.trace import Status, StatusCode
        import json as json_lib

        tracer = trace.get_tracer(__name__)

        # Extract parameters
        messages = kwargs.get("messages", [])
        model_name = kwargs.get("model", "unknown")
        temperature = kwargs.get("temperature")

        # Build OpenInference format attributes
        span_attributes = {
            "openinference.span.kind": "LLM",
            "llm.model_name": model_name,
            "llm.provider": "openai",
            "input.mime_type": "application/json",
        }

        # Add input messages
        if messages:
            span_attributes["input.value"] = json_lib.dumps({"messages": messages})
            for idx, msg in enumerate(messages):
                role = msg.get("role", "unknown")
                content = msg.get("content", "")
                span_attributes[f"llm.input_messages.{idx}.message.role"] = role
                span_attributes[f"llm.input_messages.{idx}.message.content"] = str(
                    content
                )[
                    :200
                ]  # Truncate

        # Add invocation parameters
        invocation_params = {
            "model": model_name,
            "stream": kwargs.get("stream", False),
        }
        if temperature is not None:
            invocation_params["temperature"] = temperature
        span_attributes["llm.invocation_parameters"] = json_lib.dumps(invocation_params)

        # Create span
        with tracer.start_as_current_span(
            "completion", kind=trace.SpanKind.CLIENT, attributes=span_attributes
        ) as span:
            try:
                # Call original method
                response = await self._original_create(*args, **kwargs)

                # Record token usage (OpenInference format)
                if hasattr(response, "usage") and response.usage:
                    usage = response.usage
                    span.set_attribute("llm.token_count.prompt", usage.prompt_tokens)
                    span.set_attribute(
                        "llm.token_count.completion", usage.completion_tokens
                    )
                    span.set_attribute("llm.token_count.total", usage.total_tokens)

                    # Add detailed token info if available
                    if (
                        hasattr(usage, "prompt_tokens_details")
                        and usage.prompt_tokens_details
                    ):
                        details = usage.prompt_tokens_details
                        if hasattr(details, "cached_tokens"):
                            span.set_attribute(
                                "llm.token_count.prompt_details.cache_read",
                                details.cached_tokens,
                            )

                    if (
                        hasattr(usage, "completion_tokens_details")
                        and usage.completion_tokens_details
                    ):
                        details = usage.completion_tokens_details
                        if hasattr(details, "reasoning_tokens"):
                            span.set_attribute(
                                "llm.token_count.completion_details.reasoning",
                                details.reasoning_tokens,
                            )

                # Record output message
                if hasattr(response, "choices") and response.choices:
                    choice = response.choices[0]
                    msg = choice.message

                    if hasattr(msg, "content") and msg.content:
                        content_str = str(msg.content)[:500]  # Truncate
                        span.set_attribute("output.value", content_str)
                        span.set_attribute(
                            "llm.output_messages.0.message.role", msg.role
                        )
                        span.set_attribute(
                            "llm.output_messages.0.message.content", content_str
                        )

                    # Tool call format fix
                    if (
                        hasattr(msg, "content")
                        and msg.content
                        and isinstance(msg.content, str)
                    ):
                        if not msg.tool_calls:
                            tool_calls = self._parse_tool_calls(msg.content)
                            if tool_calls:
                                logger.info(
                                    f"✅ Fixed {len(tool_calls)} tool calls from non-standard format"
                                )
                                msg.tool_calls = tool_calls
                                span.set_attribute("autogen.format_fixed", True)
                                span.set_attribute(
                                    "autogen.tool_calls_count", len(tool_calls)
                                )

                span.set_status(Status(StatusCode.OK))
                return response

            except Exception as e:
                span.set_status(Status(StatusCode.ERROR, str(e)))
                span.record_exception(e)
                raise

    def _parse_tool_calls(self, content: str):
        """Parse tool calls from JSON content.

        Supports:
        1. Single line JSON: {"name": "tool_name", "arguments": {...}}
        2. Multi-line JSON (newline separated)
        3. Function names with "functions." prefix

        Args:
            content: Content string potentially containing JSON tool calls

        Returns:
            List of ChatCompletionMessageToolCall objects or None
        """
        from openai.types.chat.chat_completion_message_tool_call import (
            ChatCompletionMessageToolCall,
            Function,
        )

        tool_calls = []
        try:
            # Split by lines (support multiple tool calls)
            lines = [line.strip() for line in content.split("\n") if line.strip()]

            for line in lines:
                try:
                    # Parse JSON
                    data = json.loads(line)

                    # Check required fields
                    if "name" in data and "arguments" in data:
                        # Remove "functions." prefix
                        tool_name = data["name"].replace("functions.", "")

                        # Ensure arguments is a string
                        args = data["arguments"]
                        if isinstance(args, dict):
                            args = json.dumps(args)

                        # Build standard tool_call object
                        tool_calls.append(
                            ChatCompletionMessageToolCall(
                                id=f"call_{len(tool_calls)}",
                                type="function",
                                function=Function(name=tool_name, arguments=args),
                            )
                        )

                except (json.JSONDecodeError, KeyError):
                    # Ignore unparseable lines
                    continue

        except Exception as e:
            logger.debug(f"Parse tool calls failed: {e}")

        return tool_calls if tool_calls else None

    def __getattr__(self, name):
        """Proxy all other attributes to the base client."""
        return getattr(self._client, name)


class InterviewCommunicationAutogen:
    """AutoGen implementation for Interview Communication

    Migrated from CrewAI to maintain consistent functionality:
    - Prepares interview materials and communication templates
    - Uses MCP tools for content generation
    - Returns comprehensive interview package
    """

    def __init__(self):
        """Initialize Interview Communication AutoGen"""
        # Load YAML configurations manually
        config_dir = Path(__file__).parent / "config"
        with open(config_dir / "agents.yaml", "r", encoding="utf-8") as f:
            self.agents_config = yaml.safe_load(f)
        with open(config_dir / "tasks.yaml", "r", encoding="utf-8") as f:
            self.tasks_config = yaml.safe_load(f)

        # Process model name: remove "openai/" prefix if present
        model_name = os.environ.get("MODEL_NAME", "gpt-4")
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
            base_url=os.environ.get("OPENAI_API_BASE"),
            temperature=float(os.environ.get("TEMPERATURE", 0.7)),
            model_info=model_info,
        )

        # Wrap with ToolCallFormatFixerClient for non-standard format support and tracing
        self.model_client = ToolCallFormatFixerClient(base_client)
        logger.info(
            "Model client wrapped with ToolCallFormatFixerClient for format fixing and tracing"
        )

        # MCP server configuration
        self.mcp_server_url = os.environ.get(
            "MCP_SERVER_URL", "http://127.0.0.1:8150/sse"
        )

        # Delayed agent initialization
        self._coordinator_agent = None
        self._long_term_memory = None

        logger.info("InterviewCommunicationAutogen initialized")

    async def _create_coordinator_agent(self) -> AssistantAgent:
        """Create the interview coordinator agent with MCP tools

        Returns:
            AssistantAgent instance configured for interview coordination
        """
        agent_config = self.agents_config["interview_coordinator"]

        # Build system message from YAML config
        system_message = f"""{agent_config['role']}

Goal: {agent_config['goal']}

Backstory: {agent_config['backstory']}
"""

        # Load MCP tools asynchronously
        tools = await self._create_interview_tools()

        # Get long-term memory (shared singleton)
        if self._long_term_memory is None:
            self._long_term_memory = await get_long_term_memory(
                agent_name="interview_coordinator"
            )

        # Extract max_iter and map to max_tool_iterations (AutoGen native parameter)
        # Default: 10 (recommended per MULTI_FRAMEWORK_RETRY_GUIDE)
        max_iter = agent_config.get("max_iter", 6)

        # Create AssistantAgent instance with short-term and long-term memory
        agent = AssistantAgent(
            name="interview_coordinator",
            model_client=self.model_client,
            tools=tools,
            system_message=system_message,
            description=agent_config["role"],
            max_tool_iterations=max_iter,  # Map max_iter to AutoGen's max_tool_iterations
            model_context=BufferedChatCompletionContext(buffer_size=30),  # Short-term memory
            memory=[self._long_term_memory],  # Long-term memory
        )

        logger.info(
            f"Interview coordinator agent created (max_tool_iterations={max_iter}, short-term buffer=30, long-term memory enabled)"
        )
        return agent

    async def _create_interview_tools(self) -> List:
        """Load interview preparation tools from MCP server

        Returns:
            List of filtered MCP tools
        """
        try:
            # Create SSE server parameters
            server_params = SseServerParams(
                url=self.mcp_server_url,
                timeout=30,
                sse_read_timeout=300,
            )

            # Get all tools from MCP server
            logger.info(f"Loading tools from MCP server: {self.mcp_server_url}")
            all_tools = await mcp_server_tools(server_params)

            # Filter allowed tools
            allowed_tools = [
                "comprehensive_interview_material_generator",
                "email_template_generator",
            ]

            filtered_tools = [tool for tool in all_tools if tool.name in allowed_tools]

            logger.info(
                f"Loaded {len(filtered_tools)} interview tools: {[t.name for t in filtered_tools]}"
            )
            return filtered_tools

        except Exception as e:
            logger.error(f"Error loading MCP tools: {e}")
            return []

    async def kickoff(self, inputs: Dict[str, Any]) -> str:
        """Execute interview materials preparation

        Args:
            inputs: Dictionary containing:
                - job_title: str
                - company_name: str
                - job_analysis_result: str (optional)
                - candidate_evaluation_result: str (optional)

        Returns:
            str: Complete interview materials package
        """
        # Create agent if not already created
        if self._coordinator_agent is None:
            self._coordinator_agent = await self._create_coordinator_agent()

        # Extract inputs
        job_title = inputs.get("job_title", "")
        company_name = inputs.get("company_name", "")
        job_analysis = inputs.get("job_analysis_result", "")
        candidate_evaluation = inputs.get("candidate_evaluation_result", "")

        # Build task description from YAML config
        task_config = self.tasks_config["prepare_interview_materials"]
        task_description = task_config["description"].format(
            job_title=job_title, company_name=company_name
        )

        # Add context if available
        context_parts = []
        if job_analysis:
            context_parts.append(f"Job Analysis Results:\n{job_analysis}")
        if candidate_evaluation:
            context_parts.append(
                f"Candidate Evaluation Results:\n{candidate_evaluation}"
            )

        if context_parts:
            task_description = (
                f"{task_description}\n\n{'='*60}\nCONTEXT INFORMATION:\n{'='*60}\n\n"
                + "\n\n".join(context_parts)
            )

        # Add expected output format
        expected_output = task_config["expected_output"]
        task_description = f"{task_description}\n\nExpected Output:\n{expected_output}"

        logger.info(f"Executing interview materials preparation for: {job_title}")

        # Execute agent task
        result = await self._coordinator_agent.run(task=task_description)

        # Extract result from messages
        output_text = self._extract_result(result)

        if self._long_term_memory and output_text:
            try:
                memory_payload = MemoryContent(
                    content=(
                        f"[Interview Materials] Role: {job_title[:200]} at {company_name[:200]}\n"
                        f"Output:\n{output_text[:3000]}"
                    ),
                    mime_type=MemoryMimeType.TEXT,
                    metadata={
                        "type": "interview_materials",
                        "job_title": job_title[:200],
                        "company": company_name[:200],
                    },
                )
                await self._long_term_memory.add(memory_payload)
                logger.info("Saved interview materials to long-term memory")
            except Exception as e:
                logger.warning(f"Failed to save interview materials to memory: {e}")

        logger.info("Interview materials preparation completed")
        return output_text

    def _extract_result(self, result) -> str:
        """Extract comprehensive result from agent execution result

        Collects:
        1. All tool execution results (interview questions, email templates)
        2. Agent text responses and summaries
        3. Structured output formatting

        Args:
            result: Agent execution result containing messages history

        Returns:
            str: Complete interview materials package with all generated content
        """
        output_sections = []
        tool_outputs = {}
        agent_summaries = []

        logger.info(f"Extracting result from {len(result.messages)} messages")

        # Process all messages to collect outputs
        for idx, msg in enumerate(result.messages):
            msg_type = type(msg).__name__

            # 1. Collect tool execution results (the actual generated content)
            if isinstance(msg, ToolCallExecutionEvent):
                # Tool execution contains the actual tool return value
                if hasattr(msg, "content") and msg.content:
                    try:
                        # Parse tool content (usually JSON list format)
                        content_str = str(msg.content)

                        # Try to parse as JSON if it looks like JSON
                        if content_str.strip().startswith(
                            "["
                        ) or content_str.strip().startswith("{"):
                            try:
                                parsed = json.loads(content_str)
                                # Extract text from parsed JSON
                                if isinstance(parsed, list):
                                    for item in parsed:
                                        if isinstance(item, dict) and "text" in item:
                                            tool_outputs[f"tool_{idx}"] = item["text"]
                                        elif isinstance(item, dict):
                                            tool_outputs[f"tool_{idx}"] = json.dumps(
                                                item, indent=2
                                            )
                                        else:
                                            tool_outputs[f"tool_{idx}"] = str(item)
                                elif isinstance(parsed, dict) and "text" in parsed:
                                    tool_outputs[f"tool_{idx}"] = parsed["text"]
                                else:
                                    tool_outputs[f"tool_{idx}"] = content_str
                            except json.JSONDecodeError:
                                # Not JSON, use as-is
                                tool_outputs[f"tool_{idx}"] = content_str
                        else:
                            # Plain text content
                            tool_outputs[f"tool_{idx}"] = content_str

                        logger.debug(
                            f"Collected tool output {idx}: {len(content_str)} chars"
                        )
                    except Exception as e:
                        logger.warning(f"Error parsing tool output {idx}: {e}")

            # 2. Collect agent text responses (summaries, transitions)
            elif isinstance(msg, TextMessage):
                if msg.source == "interview_coordinator":
                    content = str(msg.content).strip()
                    # Filter out empty or very short responses
                    if content and len(content) > 10:
                        # Skip if it's just a tool call acknowledgment
                        if not content.startswith('{"name"') and not content.startswith(
                            '[{"name"'
                        ):
                            agent_summaries.append(content)
                            logger.debug(
                                f"Collected agent text {idx}: {len(content)} chars"
                            )

        logger.info(
            f"Extracted {len(tool_outputs)} tool outputs and {len(agent_summaries)} agent summaries"
        )

        # Build final output
        if tool_outputs or agent_summaries:
            # Add tool outputs first (these contain the actual generated materials)
            if tool_outputs:
                output_sections.append("# Interview Materials Package\n")
                for key in sorted(tool_outputs.keys()):
                    content = tool_outputs[key]
                    # Clean up content
                    if content.strip():
                        output_sections.append(content)
                        output_sections.append("")  # Add spacing

            # Add agent summaries if they provide additional context
            if agent_summaries:
                # Filter out redundant summaries
                unique_summaries = []
                for summary in agent_summaries:
                    # Skip if summary is already in tool outputs
                    if not any(
                        summary in tool_out for tool_out in tool_outputs.values()
                    ):
                        unique_summaries.append(summary)

                if unique_summaries:
                    output_sections.append("\n---\n## Additional Notes\n")
                    output_sections.extend(unique_summaries)

            result_text = "\n".join(output_sections)
            logger.info(
                f"Final result: {len(result_text)} chars from {len(output_sections)} sections"
            )
            return result_text

        # Fallback: try to extract from last message
        logger.warning("No tool outputs or summaries found, using fallback")
        if result.messages:
            last_message = result.messages[-1]
            if hasattr(last_message, "content") and last_message.content:
                return str(last_message.content)

        return "Interview materials preparation completed but no output was generated."

    async def stop(self) -> None:
        """Clean up resources

        Note: AutoGen agents don't require explicit cleanup,
        but this method is kept for interface compatibility.
        """
        try:
            if self.model_client:
                await self.model_client.close()
                logger.info("Model client resources cleaned up successfully")
        except Exception as e:
            logger.warning(f"Error during cleanup: {e}")
        
        # Close long-term memory (module-level singleton)
        await close_long_term_memory()
