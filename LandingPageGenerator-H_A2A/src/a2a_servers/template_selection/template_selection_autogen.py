"""Template Selection - AutoGen Implementation"""

import logging
import os
import re
import json
from pathlib import Path
from typing import Optional, Any

import yaml
from dotenv import load_dotenv
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.messages import TextMessage
from autogen_ext.models.openai import OpenAIChatCompletionClient
from autogen_ext.models.openai._openai_client import ModelInfo
from autogen_core.model_context import BufferedChatCompletionContext
from autogen_core.memory import MemoryContent, MemoryMimeType
from autogen_ext.memory.chromadb import ChromaDBVectorMemory, PersistentChromaDBVectorMemoryConfig
from autogen_ext.tools.mcp import mcp_server_tools, SseServerParams
from langfuse import Langfuse
from openai.types.chat.chat_completion_message_tool_call import (
    ChatCompletionMessageToolCall,
    Function,
)
from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode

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


async def get_long_term_memory(agent_name: str = "template_selection") -> Any:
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
    """Wrapper: fix non-standard tool call formats and trace LLM calls"""

    def __init__(self, base_client):
        self._client = base_client
        self._original_create = self._client._client.chat.completions.create
        # Replace with wrapped async method
        self._client._client.chat.completions.create = (
            lambda *args, **kwargs: self._wrapped_create(*args, **kwargs)
        )
        logger.info("[ToolCallFormatFixer] Initialized with tracing support")

    async def _wrapped_create(self, *args, **kwargs):
        """Wrap OpenAI create() to add tracing and format fixes"""
        tracer = trace.get_tracer(__name__)

        # Extract parameters
        messages = kwargs.get("messages", [])
        model_name = kwargs.get("model", "unknown")
        temperature = kwargs.get("temperature")

        # Build OpenInference-style attributes
        span_attributes = {
            "openinference.span.kind": "LLM",
            "llm.model_name": model_name,
            "llm.provider": "openai",
            "input.mime_type": "application/json",
        }

        # Add input messages
        if messages:
            span_attributes["input.value"] = json.dumps({"messages": messages})
            for idx, msg in enumerate(messages):
                role = msg.get("role", "unknown")
                content = msg.get("content", "")
                span_attributes[f"llm.input_messages.{idx}.message.role"] = role
                span_attributes[f"llm.input_messages.{idx}.message.content"] = str(
                    content
                )[:500]

        # Add invocation parameters
        invocation_params = {
            "model": model_name,
            "stream": kwargs.get("stream", False),
        }
        if temperature is not None:
            invocation_params["temperature"] = temperature
        span_attributes["llm.invocation_parameters"] = json.dumps(invocation_params)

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

                    # Add detailed token info (e.g., cache, reasoning tokens)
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

                # Record output messages
                if hasattr(response, "choices") and response.choices:
                    choice = response.choices[0]
                    msg = choice.message

                    if hasattr(msg, "content") and msg.content:
                        span.set_attribute("output.value", str(msg.content)[:500])
                        span.set_attribute(
                            "llm.output_messages.0.message.role", msg.role
                        )
                        span.set_attribute(
                            "llm.output_messages.0.message.content",
                            str(msg.content)[:500],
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
                                span.set_attribute(
                                    "autogen.tool_names",
                                    [tc.function.name for tc in tool_calls],
                                )

                span.set_status(Status(StatusCode.OK))
                return response

            except Exception as e:
                span.set_status(Status(StatusCode.ERROR, str(e)))
                span.record_exception(e)
                logger.error(f"[ToolCallFormatFixer] LLM call failed: {e}")
                raise

    def _parse_tool_calls(self, content: str):
        """Parse tool calls from JSON content.

        Supported formats:
        1. Single-line JSON: {"name": "tool_name", "arguments": {...}}
        2. Multi-line JSON (newline separated)
        3. Function names with the \"functions.\" prefix
        """
        tool_calls = []
        try:
            # Split by lines (supports multiple tool calls)
            lines = [line.strip() for line in content.split("\n") if line.strip()]

            for line in lines:
                try:
                    # Parse JSON
                    data = json.loads(line)

                    # Check required fields
                    if "name" in data and "arguments" in data:
                        # Remove the "functions." prefix
                        tool_name = data["name"].replace("functions.", "")

                        # Ensure arguments is a string
                        args = data["arguments"]
                        if isinstance(args, dict):
                            args = json.dumps(args)

                        # Build standard tool_call object
                        tool_calls.append(
                            ChatCompletionMessageToolCall(
                                id=f"call_{len(tool_calls)}",  # generate unique ID
                                type="function",
                                function=Function(name=tool_name, arguments=args),
                            )
                        )
                        logger.debug(f"[ToolCallFormatFixer] Parsed tool: {tool_name}")

                except (json.JSONDecodeError, KeyError) as e:
                    # Ignore unparseable lines
                    logger.debug(f"[ToolCallFormatFixer] Failed to parse line: {e}")
                    continue

        except Exception as e:
            logger.debug(f"[ToolCallFormatFixer] Parse tool calls failed: {e}")

        # Return None if no tool calls were parsed
        return tool_calls if tool_calls else None

    def __getattr__(self, name):
        """Delegate all other attributes and methods to the base client"""
        return getattr(self._client, name)


class TemplateSelectionAutogen:
    """Template Selection implementation using AutoGen framework"""

    def __init__(self):
        """Initialize the Template Selection AutoGen system"""

        # Load YAML configurations manually
        config_dir = Path(__file__).parent / "config"
        with open(config_dir / "agents.yaml", "r") as f:
            self.agents_config = yaml.safe_load(f)
        with open(config_dir / "tasks.yaml", "r") as f:
            self.tasks_config = yaml.safe_load(f)

        # Extract max_iter for AutoGen max_tool_iterations mapping
        # According to MULTI_FRAMEWORK_RETRY_GUIDE.md, AutoGen uses max_tool_iterations
        agent_config = self.agents_config["senior_react_engineer"]
        self.max_iter = agent_config.get(
            "max_iter", 6
        )  # Default matches config/agents.yaml
        logger.info(
            f"Agent max_iter configured: {self.max_iter} (will map to max_tool_iterations)"
        )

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

        # Wrap as format-fixing + tracing client
        self.model_client = ToolCallFormatFixerClient(base_client)

        # MCP server configuration
        self.mcp_server_url = os.environ.get(
            "MCP_SERVER_URL", "http://127.0.0.1:8150/sse"
        )

        # Agent will be created lazily
        self._engineer_agent: Optional[AssistantAgent] = None
        self._long_term_memory = None

        logger.info("TemplateSelectionAutogen initialized")

    async def _create_engineer_agent(self) -> AssistantAgent:
        """Create the Senior React Engineer agent with template selection tools"""
        agent_config = self.agents_config["senior_react_engineer"]

        # Construct system message from YAML config
        system_message = f"""{agent_config['role']}

Goal: {agent_config['goal']}

Backstory: {agent_config['backstory']}"""

        # Load tools from MCP server
        tools = await self._create_template_tools()

        # Get long-term memory (shared singleton)
        if self._long_term_memory is None:
            self._long_term_memory = await get_long_term_memory(
                agent_name="senior_react_engineer"
            )

        # Map max_iter to AutoGen's max_tool_iterations (native parameter)
        # Reference: MULTI_FRAMEWORK_RETRY_GUIDE.md Section 3.3
        # Create AssistantAgent with short-term and long-term memory
        agent = AssistantAgent(
            name="senior_react_engineer",
            model_client=self.model_client,
            tools=tools,
            system_message=system_message,
            description=agent_config["role"],
            max_tool_iterations=self.max_iter,  # AutoGen native retry parameter
            model_context=BufferedChatCompletionContext(buffer_size=30),  # Short-term memory
            memory=[self._long_term_memory],  # Long-term memory
        )

        logger.info(
            f"Senior React Engineer agent created with max_tool_iterations={self.max_iter}, short-term buffer=30, long-term memory enabled"
        )
        return agent

    async def _create_template_tools(self) -> list:
        """Load template selection tools from MCP server"""
        try:
            # Create SSE server parameters
            server_params = SseServerParams(
                url=self.mcp_server_url,
                timeout=30,
                sse_read_timeout=300,
            )

            # Async fetch all tools
            logger.info(f"Loading tools from MCP server: {self.mcp_server_url}")
            all_tools = await mcp_server_tools(server_params)

            # Filter allowed tools
            allowed_tools = [
                "learn_landing_page_options",
            ]

            filtered_tools = [tool for tool in all_tools if tool.name in allowed_tools]

            logger.info(
                f"Loaded {len(filtered_tools)} template tools: {[t.name for t in filtered_tools]}"
            )
            return filtered_tools

        except Exception as e:
            logger.error(f"Error loading MCP tools: {e}")
            return []

    async def kickoff(self, idea: str) -> str:
        """
        Execute template selection task

        Args:
            idea: The expanded idea to select template for

        Returns:
            Template filename (e.g., "product-template.html")
        """
        # Create agent if not created
        if self._engineer_agent is None:
            self._engineer_agent = await self._create_engineer_agent()

        # Format task description
        task_config = self.tasks_config["choose_template_task"]
        task_description = task_config["description"].format(idea=idea)

        logger.info("Executing template selection task")

        # Run agent on task
        result = await self._engineer_agent.run(task=task_description)

        # Extract template name from result
        template_name = self._extract_template_name(result)

        # Save selection to long-term memory for future reference
        if self._long_term_memory and template_name:
            try:
                selection_memory = MemoryContent(
                    content=(
                        f"[Template Selection] Idea: {idea[:500]}\n"
                        f"Selected Template: {template_name}"
                    ),
                    mime_type=MemoryMimeType.TEXT,
                    metadata={
                        "type": "template_selection",
                        "template": template_name,
                        "idea": idea[:200],
                    },
                )
                await self._long_term_memory.add(selection_memory)
                logger.info("Saved template selection to long-term memory")
            except Exception as e:
                logger.warning(f"Failed to save template selection to memory: {e}")

        logger.info(f"Template selected: {template_name}")
        return template_name

    def _extract_template_name(self, result) -> str:
        """
        Extract template filename from agent result

        Args:
            result: Agent run result containing messages

        Returns:
            Template filename string
        """
        # Iterate through messages in reverse to find template name
        for msg in reversed(result.messages):
            if isinstance(msg, TextMessage):
                content = msg.content.strip()

                # Method 1: Direct match for template filename pattern
                template_pattern = r"(product-template\.html|hero-template\.html|service-template\.html|portfolio-template\.html|contact-template\.html)"
                match = re.search(template_pattern, content, re.IGNORECASE)
                if match:
                    template_name = match.group(1)
                    # Ensure lowercase
                    return template_name.lower()

                # Method 2: Try to find any .html file mention
                html_match = re.search(r"(\w+-template\.html)", content, re.IGNORECASE)
                if html_match:
                    return html_match.group(1).lower()

                # Method 3: If content is just the filename
                if content.endswith("-template.html"):
                    return content.lower()

        # Fallback: Default to hero template
        logger.warning(
            "Could not extract template name from result, defaulting to hero-template.html"
        )
        return "hero-template.html"

    async def stop(self) -> None:
        """Clean up resources"""
        try:
            if self.model_client:
                await self.model_client.close()
                logger.info("Model client resources cleaned up successfully")
        except Exception as e:
            logger.warning(f"Error during cleanup: {e}")
        
        # Close long-term memory (module-level singleton)
        await close_long_term_memory()
