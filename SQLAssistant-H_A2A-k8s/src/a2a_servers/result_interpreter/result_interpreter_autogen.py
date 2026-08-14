"""
Result Interpreter AutoGen Implementation

This module implements the result interpreter logic using AutoGen agents,
replacing the original CrewAI implementation while maintaining identical functionality.
"""

import json
import logging
import os
import re
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv
from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.messages import TextMessage
from autogen_ext.tools.mcp import SseServerParams, mcp_server_tools
from ..shared.deepseek_model_client import DeepSeekModelClient
from pydantic import ValidationError

from shared import QueryInterpretation
from langfuse import Langfuse

logger = logging.getLogger(__name__)
load_dotenv()
def _get_otel_trace_context():
    """Extract OpenTelemetry trace context for Langfuse."""
    try:
        from opentelemetry import trace
        span = trace.get_current_span()
        ctx = span.get_span_context()
        if not ctx or not ctx.is_valid:
            return None
        return {
            "trace_id": format(ctx.trace_id, "032x"),
            "parent_span_id": format(ctx.span_id, "016x"),
        }
    except Exception:
        return None



class ToolCallFormatFixerClient:
    """Wrapper: fix non-standard formats and trace LLM calls"""

    def __init__(self, base_client, model_name: str, langfuse_client=None):
        self._client = base_client
        self.model_name = model_name
        self._langfuse_client = langfuse_client
        self._original_create = self._client._client.chat.completions.create
        # Replace with wrapped async method
        self._client._client.chat.completions.create = (
            lambda *args, **kwargs: self._wrapped_create(*args, **kwargs)
        )

    async def _wrapped_create(self, *args, **kwargs):
        """Wrap OpenAI create() to add tracing and format fixes"""
        trace_context = _get_otel_trace_context()
        with self._langfuse_client.start_as_current_observation(as_type="span", name="result_interpreter_llm_call", trace_context=trace_context):
            # Keep one explicit Langfuse parent span here and let OpenLit attach
            # its OpenAI generation spans beneath the active context.
            response = await self._original_create(*args, **kwargs)

            if hasattr(response, "choices") and response.choices:
                choice = response.choices[0]
                msg = choice.message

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

            return response

    def _parse_tool_calls(self, content: str):
        """Parse tool calls from JSON content

        Supported formats:
        1. Single-line JSON: {"name": "tool_name", "arguments": {...}}
        2. Multi-line JSON (separated by newlines)
        3. Function names with the "functions." prefix
        """
        from openai.types.chat.chat_completion_message_tool_call import (
            ChatCompletionMessageToolCall,
            Function,
        )

        tool_calls = []
        try:
            # Split by line (supports multiple tool calls)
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
                                id=f"call_{len(tool_calls)}",  # Generate unique ID
                                type="function",
                                function=Function(name=tool_name, arguments=args),
                            )
                        )

                except (json.JSONDecodeError, KeyError):
                    # Ignore lines that cannot be parsed
                    continue

        except Exception as e:
            logger.debug(f"Parse tool calls failed: {e}")

        # Return None if no tool calls were parsed
        return tool_calls if tool_calls else None

    def __getattr__(self, name):
        """Delegate all other attributes and methods to the base client"""
        return getattr(self._client, name)


class ResultInterpreterAutogen:
    """
    AutoGen implementation of the result interpreter.

    This class uses AutoGen's AssistantAgent to execute SQL queries
    and provide business-friendly interpretations of the results.
    """

    def __init__(self):
        """Initialize the Result Interpreter with AutoGen agents."""
        logger.info("Initializing ResultInterpreterAutogen")
        self.langfuse_client = Langfuse(
            secret_key=os.environ.get("LANGFUSE_SECRET_KEY"),
            public_key=os.environ.get("LANGFUSE_PUBLIC_KEY"),
            host=os.environ.get("LANGFUSE_HOST", "http://localhost:3000"),
        )

        # Load configuration files
        config_dir = Path(__file__).parent / "config"
        with open(config_dir / "agents.yaml", "r") as f:
            self.agents_config = yaml.safe_load(f)
        with open(config_dir / "tasks.yaml", "r") as f:
            self.tasks_config = yaml.safe_load(f)

        self.model_name = os.environ.get("RESULT_INTERPRETER_MODEL", "gpt-4o-mini")
        if "/" in self.model_name:
            self.model_name = self.model_name.split("/", 1)[1]

        # Initialize DeepSeek model client with raw AsyncOpenAI SDK
        # (bypasses autogen_ext OpenAIChatCompletionClient which has
        #  APIConnectionError issues with DeepSeek API)
        self.model_client = DeepSeekModelClient(
            model=self.model_name,
            api_key=os.environ.get("OPENAI_API_KEY"),
            base_url=os.environ.get("OPENAI_API_BASE"),
            temperature=0.1,
            model_info={
                "vision": False,
                "function_calling": True,
                "json_output": False,
                "structured_output": False,
                "family": "unknown",
                "multiple_system_messages": False,
            },
        )

        # MCP server configuration
        self.mcp_server_url = os.environ.get(
            "MCP_SERVER_URL", "http://127.0.0.1:8123/sse"
        )

        # Delayed agent initialization
        self._interpreter_agent = None

    async def _create_interpreter_agent(self) -> AssistantAgent:
        """Create the interpreter agent with SQL execution tools."""
        agent_config = self.agents_config["result_interpreter_agent"]

        # Build system message from config
        system_message = f"""{agent_config['role']}

Goal: {agent_config['goal']}

Backstory: {agent_config['backstory']}
"""

        # Load tools asynchronously
        tools = await self._create_sql_tools()

        # Get max_iter from config (AutoGen uses this for max_tool_iterations)
        max_tool_iterations = agent_config.get("max_iter", 5)
        logger.info(
            f"Result interpreter agent max_tool_iterations set to: {max_tool_iterations}"
        )

        # Create AssistantAgent with max_tool_iterations (AutoGen native parameter)
        agent = AssistantAgent(
            name="result_interpreter",
            model_client=self.model_client,
            tools=tools,
            system_message=system_message,
            description=agent_config["role"],
            max_tool_iterations=max_tool_iterations,  # AutoGen native parameter (default=1)
            memory=None,  # Explicitly disable memory to prevent ChromaDBVectorMemory injection of extra system messages
        )

        return agent

    async def _create_sql_tools(self) -> list:
        """Load SQL execution tools from MCP server."""
        try:
            # Create SSE server parameters
            server_params = SseServerParams(
                url=self.mcp_server_url,
                timeout=30.0,
                sse_read_timeout=300.0,
            )

            # Get all tools asynchronously
            logger.info(f"Loading tools from MCP server: {self.mcp_server_url}")
            all_tools = await mcp_server_tools(server_params)

            # Filter tools for result interpretation
            allowed_tools = [
                "run_sql_query",  # Required for executing SQL
                "count_rows",  # Optional for verification
            ]

            filtered_tools = [tool for tool in all_tools if tool.name in allowed_tools]

            logger.info(
                f"Loaded {len(filtered_tools)} SQL tools: "
                f"{[t.name for t in filtered_tools]}"
            )
            return filtered_tools

        except Exception as e:
            logger.error(f"Error loading MCP tools: {e}")
            return []

    async def kickoff_async(self, inputs: dict) -> QueryInterpretation:
        """
        Execute the result interpretation task.

        Args:
            inputs: Dictionary containing:
                - user_input: Original natural language query
                - reviewed_sqlquery: The approved SQL query
                - query_result: Results from query execution

        Returns:
            QueryInterpretation object with structured insights
        """
        user_input = inputs.get("user_input", "")
        reviewed_sqlquery = inputs.get("reviewed_sqlquery", "")
        query_result = inputs.get("query_result", "")

        logger.info(f"Interpreting results for: {user_input[:50]}...")

        # Create agent if not already created
        if self._interpreter_agent is None:
            self._interpreter_agent = await self._create_interpreter_agent()

        # Build task description from config
        task_config = self.tasks_config["interpret_task"]
        task_description = f"""{task_config['description']}

CONTEXT:
- User's Original Question: {user_input}
- SQL Query to Execute: {reviewed_sqlquery}
- Query Result (if already available): {query_result if query_result else 'Not yet executed - you must use run_sql_query tool'}

EXPECTED OUTPUT:
{task_config['expected_output']}

Please analyze the results and provide your interpretation in the following JSON format:
{{
    "title": "Brief title for this analysis",
    "summary": "Executive summary of findings",
    "insights": "Key insights and patterns observed",
    "recommendations": "Actionable recommendations based on the data"
}}
"""

        logger.info("Executing interpretation task with AutoGen")
        with self.langfuse_client.start_as_current_observation(as_type="span", name="result_interpreter_agent_run", trace_context=_get_otel_trace_context()):
            result = await self._interpreter_agent.run(task=task_description)

        # Extract interpretation from agent response
        interpretation = self._extract_interpretation_from_response(result, user_input)

        logger.info("Result interpretation completed")
        return interpretation

    def _extract_interpretation_from_response(
        self, result: Any, user_input: str
    ) -> QueryInterpretation:
        """
        Extract QueryInterpretation from AutoGen agent response.

        Args:
            result: AutoGen task result
            user_input: Original user query for fallback

        Returns:
            QueryInterpretation object
        """
        # Try to find JSON in the messages
        for msg in reversed(result.messages):
            if isinstance(msg, TextMessage):
                content = msg.content

                # Try to extract JSON from markdown code block
                json_match = re.search(
                    r"```(?:json)?\s*(\{[^`]+\})\s*```", content, re.DOTALL
                )
                if json_match:
                    json_str = json_match.group(1)
                else:
                    # Try to find JSON object directly
                    json_match = re.search(
                        r'\{[^}]*"title"[^}]*"summary"[^}]*"insights"[^}]*"recommendations"[^}]*\}',
                        content,
                        re.DOTALL,
                    )
                    if json_match:
                        json_str = json_match.group(0)
                    else:
                        json_str = content

                try:
                    data = json.loads(json_str)

                    # Create QueryInterpretation from parsed data
                    interpretation = QueryInterpretation(
                        title=data.get("title", "Query Results Interpretation"),
                        summary=data.get("summary", ""),
                        insights=data.get("insights", ""),
                        recommendations=data.get("recommendations", ""),
                    )

                    logger.info(
                        f"Successfully parsed interpretation: {interpretation.title}"
                    )
                    return interpretation

                except (json.JSONDecodeError, ValidationError) as e:
                    logger.warning(f"Failed to parse interpretation response: {e}")
                    continue

        # Fallback: create interpretation from raw text
        logger.warning("Using fallback interpretation extraction")
        all_text = "\n\n".join(
            msg.content
            for msg in result.messages
            if isinstance(msg, TextMessage) and msg.source == "result_interpreter"
        )

        return QueryInterpretation(
            title=f"Results for: {user_input[:50]}...",
            summary=all_text[:500] if all_text else "Unable to interpret results",
            insights="Please review the raw agent output for insights.",
            recommendations="Manual review recommended.",
        )

    async def stop(self) -> None:
        """Clean up resources."""
        try:
            if self.model_client:
                # AutoGen client cleanup if needed
                pass
        except Exception as e:
            logger.warning(f"Error during cleanup: {e}")

        logger.info("ResultInterpreterAutogen stopped")
