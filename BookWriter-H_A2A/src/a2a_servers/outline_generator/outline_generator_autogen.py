"""AutoGen-based Outline Generator Agent

This module implements the outline generation functionality using AutoGen framework.
"""

import os
import yaml
import logging
import json
import re
from pathlib import Path
from typing import Any, List

from dotenv import load_dotenv
from pydantic import ValidationError

from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.messages import TextMessage
from autogen_agentchat.teams import RoundRobinGroupChat
from autogen_ext.models.openai import OpenAIChatCompletionClient
from autogen_ext.models.openai._openai_client import ModelInfo
from autogen_core.tools import FunctionTool
from autogen_core.model_context import BufferedChatCompletionContext
from autogen_ext.memory.chromadb import ChromaDBVectorMemory, PersistentChromaDBVectorMemoryConfig
from autogen_core.memory import MemoryContent, MemoryMimeType
from autogen_ext.tools.mcp import mcp_server_tools, SseServerParams
from langfuse import Langfuse

from ..autogen_memory_tracing import create_traced_memory

# Add parent directories to path for imports
import sys

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from shared.types import BookOutline, ChapterOutline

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
_long_term_memory_traced: Any = None  # TracedMemory or base memory
_long_term_memory_initialized: bool = False


async def get_long_term_memory(agent_name: str = "outline_generator") -> Any:
    """Get or create the shared long-term memory instance with Langfuse tracing.
    
    This ensures all test cases share the same ChromaDB collection.
    Memory is only cleared if AUTOGEN_MEMORY_CLEAR=1 environment variable is set.
    The memory is wrapped with TracedMemory for Langfuse observability.
    
    Args:
        agent_name: Name of the agent using this memory (for tracing context)
    
    Returns:
        TracedMemory wrapping ChromaDBVectorMemory (singleton)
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
        
        # Wrap with TracedMemory for Langfuse tracing
        _long_term_memory_traced = create_traced_memory(
            base_memory=_long_term_memory_base,
            langfuse_client=_langfuse_client,
            agent_name=agent_name,
            memory_type="chromadb",
        )
        
        _long_term_memory_initialized = True
        logger.info(f"Long-term memory initialized with Langfuse tracing (agent={agent_name})")
    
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
        # Replace with wrapped version
        self._client._client.chat.completions.create = lambda *args, **kwargs: self._wrapped_create(*args, **kwargs)
    
    async def _wrapped_create(self, *args, **kwargs):
        """Wrapped create method with format fixing and tracing.
        
        Returns:
            Response with fixed tool_calls if needed
        """
        from opentelemetry import trace
        from opentelemetry.trace import Status, StatusCode
        import json as json_lib
        
        tracer = trace.get_tracer(__name__)
        
        # Extract parameters for tracing
        messages = kwargs.get('messages', [])
        model_name = kwargs.get('model', 'unknown')
        temperature = kwargs.get('temperature')
        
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
        span_attributes["llm.invocation_parameters"] = json_lib.dumps(invocation_params)
        
        # Create span
        with tracer.start_as_current_span(
            "completion",
            kind=trace.SpanKind.CLIENT,
            attributes=span_attributes
        ) as span:
            try:
                # Call original method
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
                    
                    if hasattr(usage, 'completion_tokens_details') and usage.completion_tokens_details:
                        details = usage.completion_tokens_details
                        if hasattr(details, 'reasoning_tokens'):
                            span.set_attribute("llm.token_count.completion_details.reasoning", details.reasoning_tokens)
                
                # Record output messages
                if hasattr(response, 'choices') and response.choices:
                    choice = response.choices[0]
                    msg = choice.message
                    
                    if hasattr(msg, 'content') and msg.content:
                        span.set_attribute("output.value", msg.content)
                        span.set_attribute("llm.output_messages.0.message.role", msg.role)
                        span.set_attribute("llm.output_messages.0.message.content", msg.content)
                    
                    # Tool call format fixing
                    if hasattr(msg, 'content') and msg.content and isinstance(msg.content, str):
                        if not msg.tool_calls:
                            # Try to parse tool calls from content
                            tool_calls = self._parse_tool_calls(msg.content)
                            if tool_calls:
                                msg.tool_calls = tool_calls
                                logger.info(f"✅ Fixed {len(tool_calls)} tool calls from non-standard format")
                                span.set_attribute("autogen.format_fixed", True)
                                span.set_attribute("autogen.tool_calls_count", len(tool_calls))
                
                span.set_status(Status(StatusCode.OK))
                return response
                
            except Exception as e:
                span.set_status(Status(StatusCode.ERROR, str(e)))
                span.record_exception(e)
                raise
    
    def _parse_tool_calls(self, content: str):
        """Parse tool calls from JSON content string.
        
        Supports formats:
        1. Single line: {"name": "tool_name", "arguments": {...}}
        2. Multi-line (newline separated)
        3. With "functions." prefix: {"name": "functions.tool_name", ...}
        
        Args:
            content: JSON string content from model response
            
        Returns:
            List of ChatCompletionMessageToolCall objects or None
        """
        from openai.types.chat.chat_completion_message_tool_call import (
            ChatCompletionMessageToolCall,
            Function
        )
        
        tool_calls = []
        try:
            # Split by lines to support multiple tool calls
            lines = [line.strip() for line in content.split('\n') if line.strip()]
            
            for line in lines:
                try:
                    # Parse JSON
                    data = json.loads(line)
                    
                    # Check for required fields
                    if 'name' in data and 'arguments' in data:
                        # Remove "functions." prefix if present
                        tool_name = data['name'].replace('functions.', '')
                        
                        # Ensure arguments is a string
                        args = data['arguments']
                        if isinstance(args, dict):
                            args = json.dumps(args)
                        
                        # Build standard tool_call object
                        tool_calls.append(
                            ChatCompletionMessageToolCall(
                                id=f'call_{len(tool_calls)}',
                                type='function',
                                function=Function(
                                    name=tool_name,
                                    arguments=args
                                )
                            )
                        )
                        
                except (json.JSONDecodeError, KeyError):
                    # Skip unparseable lines
                    continue
                    
        except Exception as e:
            logger.debug(f"Parse tool calls failed: {e}")
        
        # Return None if no tool calls found
        return tool_calls if tool_calls else None
    
    def __getattr__(self, name):
        """Proxy all other attributes to base client."""
        return getattr(self._client, name)


class OutlineGeneratorAutogen:
    """AutoGen-based Outline Generator - Replaces CrewAI Crew"""

    def __init__(self):
        """Initialize the AutoGen agents with MCP tools."""
        load_dotenv()

        # Load configuration files (same as CrewAI)
        config_dir = Path(__file__).parent / "config"
        with open(config_dir / "agents.yaml", "r") as f:
            self.agents_config = yaml.safe_load(f)
        with open(config_dir / "tasks.yaml", "r") as f:
            self.tasks_config = yaml.safe_load(f)

        # Process model name: remove "openai/" prefix if present
        model_name = os.environ.get("MODEL_NAME", "gpt-4o")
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
            multiple_system_messages=True,  # Required when using long-term memory
        )

        # Initialize base OpenAI model client with processed model name and model_info
        base_client = OpenAIChatCompletionClient(
            model=actual_model_name,
            api_key=os.environ.get("OPENAI_API_KEY"),
            base_url=os.environ.get("OPENAI_API_BASE"),
            temperature=0.1,
            model_info=model_info,
        )
        
        # Wrap with ToolCallFormatFixerClient for format fixing and tracing
        self.model_client = ToolCallFormatFixerClient(base_client)

        # MCP server configuration
        self.mcp_server_url = os.environ.get(
            "MCP_SERVER_URL", "http://127.0.0.1:8150/sse"
        )

        self._researcher_agent = None
        self._outliner_agent = None
        self._team = None
        self._long_term_memory = None

    async def _create_research_tools(self) -> List:
        """Load research tools from MCP server.

        Returns tools from MCP server filtered for research purposes.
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

            # Filter tools needed for research
            allowed_tools = [
                "bocha_websearch_tool",
                "extract_keywords",
            ]

            filtered_tools = [tool for tool in all_tools if tool.name in allowed_tools]

            logger.info(
                f"Loaded {len(filtered_tools)} research tools from MCP server: {[t.name for t in filtered_tools]}"
            )
            return filtered_tools

        except Exception as e:
            logger.error(f"Error loading MCP tools: {e}")
            logger.warning("Falling back to empty tools list")
            return []

    async def _create_researcher_agent(self) -> AssistantAgent:
        """Create the researcher agent with web search tools."""
        agent_config = self.agents_config["researcher"]

        # Read max_iter from config (maps to max_tool_iterations in AutoGen)
        max_iter = agent_config.get("max_iter", 5)

        # Build system message from YAML config with tool usage guidance
        system_message = f"""{agent_config['role']}

Goal: {agent_config['goal']}

Backstory: {agent_config['backstory']}

TOOL USAGE TIPS:
- After gathering research via bocha_websearch_tool, consider using extract_keywords to identify core themes
- The extracted keywords help reveal natural chapter divisions and thematic patterns
- This analysis benefits the next outliner agent, though you can proceed without it if the themes are already clear
"""

        tools = await self._create_research_tools()

        logger.info(f"Creating researcher agent with {len(tools)} tools")
        logger.info(f"Available tools: {[t.name for t in tools]}")

        # Get long-term memory (shared singleton)
        if self._long_term_memory is None:
            self._long_term_memory = await get_long_term_memory()

        # Create agent with tool iteration limit (AutoGen native parameter)
        # + short-term memory (BufferedChatCompletionContext) and long-term memory (ChromaDB)
        agent = AssistantAgent(
            name="researcher",
            model_client=self.model_client,
            tools=tools,
            system_message=system_message,
            description=agent_config["role"],
            max_tool_iterations=max_iter,  # Apply max_iter as max_tool_iterations
            model_context=BufferedChatCompletionContext(buffer_size=30),  # Short-term memory
            memory=[self._long_term_memory],  # Long-term memory
        )

        logger.info(f"Researcher agent created: max_tool_iterations={max_iter}, short-term buffer=30, long-term memory enabled")
        return agent

    async def _create_outliner_agent(self) -> AssistantAgent:
        """Create the outliner agent (no tools needed)."""
        agent_config = self.agents_config["outliner"]

        # Read max_iter from config (maps to max_tool_iterations in AutoGen)
        max_iter = agent_config.get("max_iter", 5)

        # Build system message from YAML config
        system_message = f"""{agent_config['role']}

Goal: {agent_config['goal']}

Backstory: {agent_config['backstory']}

IMPORTANT: You MUST respond with valid JSON matching this schema:
{{
  "chapters": [
    {{
      "title": "Chapter title (5-10 words)",
      "description": "Chapter description (2-3 sentences)"
    }}
  ]
}}

Output ONLY the JSON structure, wrapped in triple backticks with 'json' marker.
"""

        logger.info("Creating outliner agent (no tools)")

        # Get long-term memory (shared singleton)
        if self._long_term_memory is None:
            self._long_term_memory = await get_long_term_memory()

        agent = AssistantAgent(
            name="outliner",
            model_client=self.model_client,
            tools=[],  # No tools for outliner
            system_message=system_message,
            description=agent_config["role"],
            max_tool_iterations=max_iter,  # Apply max_iter as max_tool_iterations
            model_context=BufferedChatCompletionContext(buffer_size=30),  # Short-term memory
            memory=[self._long_term_memory],  # Long-term memory
        )

        logger.info(f"Outliner agent created: max_tool_iterations={max_iter}, short-term buffer=30, long-term memory enabled")
        return agent

    async def kickoff(self, topic: str, goal: str) -> BookOutline:
        """Execute the outline generation workflow.

        Args:
            topic: The book topic
            goal: The author's vision/goal for the book

        Returns:
            BookOutline: Structured book outline with chapters
        """
        try:
            logger.info(f"Starting outline generation for topic: {topic[:50]}...")
            logger.info(f"Goal: {goal[:100]}...")

            # Create agents if not already created
            if self._researcher_agent is None:
                self._researcher_agent = await self._create_researcher_agent()
            if self._outliner_agent is None:
                self._outliner_agent = await self._create_outliner_agent()

            # Task 1: Research Topic
            research_task_config = self.tasks_config["research_topic"]
            research_description = research_task_config["description"].format(
                topic=topic, goal=goal
            )

            logger.info("Step 1: Executing research task")
            research_result = await self._researcher_agent.run(
                task=research_description
            )

            # Log tool call statistics
            tool_calls = [
                msg
                for msg in research_result.messages
                if hasattr(msg, "tool_calls") and msg.tool_calls
            ]
            logger.info(f"Research completed with {len(tool_calls)} tool call messages")

            # Extract research findings
            research_summary = ""
            for msg in research_result.messages:
                if isinstance(msg, TextMessage) and msg.source == "researcher":
                    research_summary += msg.content + "\n\n"

            # Save research findings to long-term memory for future reference
            if research_summary.strip() and self._long_term_memory:
                try:
                    research_memory_content = MemoryContent(
                        content=f"[Research on '{topic[:100]}'] {research_summary[:3000]}",
                        mime_type=MemoryMimeType.TEXT,
                        metadata={"type": "research", "topic": topic[:200], "goal": goal[:200]},
                    )
                    await self._long_term_memory.add(research_memory_content)
                    logger.info(f"Saved research summary to long-term memory ({len(research_summary)} chars)")
                except Exception as e:
                    logger.warning(f"Failed to save research to memory: {e}")

            # Task 2: Generate Outline (based on research)
            outline_task_config = self.tasks_config["generate_outline"]
            outline_description = outline_task_config["description"].format(
                topic=topic, goal=goal
            )

            # Add research context
            outline_task_with_context = f"""Research Summary:
{research_summary}

---

{outline_description}
"""

            logger.info("Step 2: Executing outline generation task")
            outline_result = await self._outliner_agent.run(
                task=outline_task_with_context
            )

            # Parse response (handle markdown code blocks)
            for msg in reversed(outline_result.messages):
                if isinstance(msg, TextMessage):
                    content = msg.content

                    # Extract JSON from markdown code blocks or plain text
                    json_match = re.search(
                        r"```(?:json)?\s*(\{[^`]+\})\s*```", content, re.DOTALL
                    )
                    if json_match:
                        json_str = json_match.group(1)
                    else:
                        # Try to find JSON object directly
                        json_match = re.search(
                            r'\{[^}]*"chapters"[^}]*\[.*?\].*?\}', content, re.DOTALL
                        )
                        if json_match:
                            json_str = json_match.group(0)
                        else:
                            json_str = content

                    try:
                        data = json.loads(json_str)

                        # Validate and convert to BookOutline
                        chapters = []
                        for ch_data in data.get("chapters", []):
                            chapter = ChapterOutline(
                                title=ch_data.get("title", ""),
                                description=ch_data.get("description", ""),
                            )
                            chapters.append(chapter)

                        outline = BookOutline(chapters=chapters)
                        logger.info(f"Generated outline with {len(chapters)} chapters")
                        
                        # Save generated outline to long-term memory for future reference
                        if self._long_term_memory and chapters:
                            try:
                                outline_text = "\n".join([
                                    f"- {ch.title}: {ch.description}" for ch in chapters
                                ])
                                outline_memory_content = MemoryContent(
                                    content=f"[Book Outline for '{topic[:100]}'] Chapters:\n{outline_text[:2500]}",
                                    mime_type=MemoryMimeType.TEXT,
                                    metadata={"type": "outline", "topic": topic[:200], "chapter_count": len(chapters)},
                                )
                                await self._long_term_memory.add(outline_memory_content)
                                logger.info(f"Saved outline to long-term memory ({len(chapters)} chapters)")
                            except Exception as e:
                                logger.warning(f"Failed to save outline to memory: {e}")
                        
                        return outline

                    except (json.JSONDecodeError, ValidationError) as e:
                        logger.warning(f"Failed to parse outline response: {e}")
                        continue

            # Fallback: Create default outline
            logger.error("Could not parse outline response, creating default")
            return BookOutline(
                chapters=[
                    ChapterOutline(
                        title=f"Introduction to {topic}",
                        description="An introductory chapter covering the fundamentals and setting the foundation for the book.",
                    )
                ]
            )

        except Exception as e:
            logger.error(f"Error executing outline generation: {e}", exc_info=True)
            raise

    async def stop(self) -> None:
        """Clean up resources."""
        try:
            if self.model_client:
                await self.model_client.close()
                logger.info("Model client resources cleaned up successfully")
        except Exception as e:
            logger.warning(f"Error during cleanup: {e}")
        
        # Close long-term memory (module-level singleton)
        await close_long_term_memory()
