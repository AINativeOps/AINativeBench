"""Job Analysis LangGraph Implementation

This module implements job analysis using LangGraph framework.
Migrated from CrewAI to LangGraph while maintaining the same functionality.
"""

import os
import json
import logging
from typing import Any, Annotated, Literal
from typing_extensions import TypedDict
from pathlib import Path

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langgraph.checkpoint.memory import InMemorySaver
from langchain_core.messages import HumanMessage, AIMessage, AnyMessage
import yaml

load_dotenv()
logger = logging.getLogger(__name__)


class GraphState(TypedDict):
    """State definition for job analysis graph"""

    messages: Annotated[list[AnyMessage], add_messages]
    job_data: dict[str, Any]
    final_result: str | None
    iteration_count: int  # Track loop iterations to prevent infinite loops


class JobAnalysisGraph:
    """LangGraph implementation for Job Analysis

    Migrated from CrewAI to maintain consistent functionality:
    - Analyzes job requirements using MCP tools
    - Researches market trends
    - Provides comprehensive job analysis
    """

    def __init__(self, llm=None, mcp_server_url=None):
        """Initialize Job Analysis Graph

        Args:
            llm: Optional language model instance
            mcp_server_url: Optional MCP server URL
        """
        # Process model name: remove "openai/" prefix if present
        model_name = os.environ.get("MODEL_NAME", "gpt-4")
        if "/" in model_name:
            model_name = model_name.split("/", 1)[1]

        # Initialize LLM
        self.llm = llm or ChatOpenAI(
            openai_api_base=os.environ.get(
                "OPENAI_API_BASE", "https://api.openai.com/v1"
            ),
            openai_api_key=os.environ.get("OPENAI_API_KEY"),
            temperature=float(os.environ.get("TEMPERATURE", 0.7)),
            model_name=model_name,
            top_p=float(os.environ.get("TOP_P", 0.3)),
        )

        # MCP server configuration
        self.mcp_server_url = mcp_server_url or os.environ.get(
            "MCP_SERVER_URL", "http://127.0.0.1:8150/sse"
        )

        # Load configurations
        self._load_config()

        # MCP tools (loaded asynchronously)
        self.mcp_client = None
        self.all_mcp_tools = []
        self.mcp_tools = []
        self.llm_with_tools = self.llm

        # Graph instance
        self.graph = None

    def _load_config(self):
        """Load agent and task configurations from YAML files"""
        config_dir = Path(__file__).parent / "config"

        # Load agents config
        with open(config_dir / "agents.yaml", "r", encoding="utf-8") as f:
            self.agents_config = yaml.safe_load(f)

        # Load tasks config
        with open(config_dir / "tasks.yaml", "r", encoding="utf-8") as f:
            self.tasks_config = yaml.safe_load(f)

        # Extract max_iter and map to recursion_limit (LangGraph native parameter)
        # Default: 8 (recommended for analysis tasks per MULTI_FRAMEWORK_RETRY_GUIDE)
        agent_config = self.agents_config.get("job_requirements_analyst", {})
        self.max_iter = agent_config.get("max_iter", 8)
        logger.info(f"Configuration loaded successfully (max_iter={self.max_iter})")

    async def _load_mcp_tools(self):
        """Load and filter MCP tools"""
        try:
            server_config = {
                "job_analysis_mcp": {
                    "url": self.mcp_server_url,
                    "transport": "sse",
                }
            }

            self.mcp_client = MultiServerMCPClient(server_config)
            self.all_mcp_tools = await self.mcp_client.get_tools()

            logger.info(f"Loaded {len(self.all_mcp_tools)} MCP tools")

            # Filter tools for job analysis
            self._filter_tools_for_job_analysis()

            # Bind tools to LLM
            if self.mcp_tools:
                self.llm_with_tools = self.llm.bind_tools(self.mcp_tools)
                logger.info(f"Bound {len(self.mcp_tools)} tools to LLM")
            else:
                logger.warning("No MCP tools available for job analysis")

        except Exception as e:
            logger.error(f"Failed to load MCP tools: {e}")
            self.mcp_tools = []
            self.llm_with_tools = self.llm

    def _filter_tools_for_job_analysis(self):
        """Filter MCP tools to only include those needed for job analysis"""
        # Only include unified_web_search tool as specified in agents config
        allowed_tools = ["unified_web_search"]

        self.mcp_tools = [
            tool for tool in self.all_mcp_tools if tool.name in allowed_tools
        ]

        logger.info(
            f"Filtered to {len(self.mcp_tools)} tools: {[t.name for t in self.mcp_tools]}"
        )

    def _create_analysis_prompt(self, job_data: dict) -> str:
        """Create evaluation prompt from YAML config and job data

        Args:
            job_data: Dictionary containing job information

        Returns:
            Formatted prompt string
        """
        agent_config = self.agents_config["job_requirements_analyst"]
        task_config = self.tasks_config["analyze_job_requirements"]

        # Extract agent info
        agent_backstory = agent_config["backstory"]
        agent_goal = agent_config["goal"]

        # Format task description
        task_description = task_config["description"].format(
            job_title=job_data.get("job_title", ""),
            company_name=job_data.get("company_name", ""),
        )

        expected_output = task_config["expected_output"]

        # Combine into comprehensive prompt
        prompt = f"""You are a {agent_config['role']}.

GOAL: {agent_goal}

BACKGROUND:
{agent_backstory}

TASK:
{task_description}

EXPECTED OUTPUT:
{expected_output}

JOB INFORMATION:
- Job Title: {job_data.get('job_title', 'N/A')}
- Company: {job_data.get('company_name', 'N/A')}
- Industry: {job_data.get('industry', 'N/A')}
- Description: {job_data.get('description', 'N/A')}
- Technical Requirements: {', '.join(job_data.get('technical_requirements', []))}
- Experience Requirements: {', '.join(job_data.get('experience_requirements', []))}
- Key Skills: {job_data.get('key_skills', 'N/A')}
- Experience Level: {job_data.get('experience_level', 'N/A')}

Please conduct the analysis now using the unified_web_search tool for market research as specified.
"""

        return prompt

    def _agent_node(self, state: GraphState) -> dict:
        """Agent node: Invoke LLM for job analysis

        Args:
            state: Current graph state

        Returns:
            Updated state with new messages
        """
        # Increment iteration count
        current_iteration = state.get("iteration_count", 0) + 1

        # First call: create initial prompt
        if not state.get("messages"):
            job_data = state["job_data"]
            prompt = self._create_analysis_prompt(job_data)
            messages = [HumanMessage(content=prompt)]
            logger.info("Created initial analysis prompt")
        else:
            # Subsequent calls: use message history
            messages = state["messages"]
            logger.info(
                f"Processing with {len(messages)} messages (iteration {current_iteration})"
            )

        # Invoke LLM with tools
        response = self.llm_with_tools.invoke(messages)

        return {"messages": [response], "iteration_count": current_iteration}

    def _should_continue(self, state: GraphState) -> Literal["tools", "format_output"]:
        """Determine whether to call tools or format output

        Args:
            state: Current graph state

        Returns:
            Next node to execute
        """
        # Check iteration limit first (prevents RecursionError)
        current_iteration = state.get("iteration_count", 0)
        if current_iteration >= self.max_iter:
            logger.warning(
                f"⚠️  Reached max iterations ({self.max_iter}), "
                f"stopping tool calls and formatting output"
            )
            return "format_output"

        messages = state.get("messages", [])
        if not messages:
            return "format_output"

        last_message = messages[-1]

        # Check if there are tool calls
        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            logger.debug(f"Tool calls detected: {len(last_message.tool_calls)}")
            return "tools"

        logger.debug("No tool calls, proceeding to format output")
        return "format_output"

    def _format_output_node(self, state: GraphState) -> dict:
        """Format the final output from agent response

        Args:
            state: Current graph state

        Returns:
            Updated state with final result
        """
        messages = state.get("messages", [])

        # Find the last AI message
        ai_messages = [m for m in messages if isinstance(m, AIMessage)]
        if not ai_messages:
            return {"final_result": "No analysis result available"}

        last_message = ai_messages[-1]
        result = last_message.content

        logger.info("Job analysis completed successfully")

        return {"final_result": result}

    def _build_graph(self) -> StateGraph:
        """Build the LangGraph state graph

        Returns:
            Compiled state graph
        """
        graph_builder = StateGraph(GraphState)

        # Add nodes
        graph_builder.add_node("agent", self._agent_node)
        if self.mcp_tools:
            graph_builder.add_node("tools", ToolNode(self.mcp_tools))
        graph_builder.add_node("format_output", self._format_output_node)

        # Add edges
        graph_builder.add_edge(START, "agent")

        if self.mcp_tools:
            # Add conditional edge from agent
            graph_builder.add_conditional_edges(
                "agent",
                self._should_continue,
                {"tools": "tools", "format_output": "format_output"},
            )
            # Tool execution loops back to agent
            graph_builder.add_edge("tools", "agent")
        else:
            # No tools available, go directly to format output
            graph_builder.add_edge("agent", "format_output")

        graph_builder.add_edge("format_output", END)

        # Compile graph with checkpointer
        checkpointer = InMemorySaver()
        return graph_builder.compile(checkpointer=checkpointer)

    async def kickoff_async(self, inputs: dict) -> "JobAnalysisResult":
        """Execute job analysis asynchronously

        Args:
            inputs: Dictionary containing job information

        Returns:
            JobAnalysisResult containing the analysis
        """
        # Load MCP tools if not already loaded
        if self.mcp_client is None:
            await self._load_mcp_tools()

        # Build graph if not already built
        if self.graph is None:
            self.graph = self._build_graph()
            logger.info("Graph built successfully")

        # Prepare initial state
        initial_state = {
            "messages": [],
            "job_data": inputs,
            "final_result": None,
            "iteration_count": 0,
        }

        # Execute graph with recursion_limit (mapped from max_iter)
        try:
            # Note: recursion_limit is kept as a safety net (2x max_iter)
            # Primary control is via iteration_count in _should_continue
            graph_config = {
                "configurable": {"thread_id": "job_analysis"},
                "recursion_limit": self.max_iter * 2 + 10,  # Safety margin
            }

            final_state = await self.graph.ainvoke(initial_state, config=graph_config)

            result_text = final_state.get("final_result", "Analysis failed")

            return JobAnalysisResult(result=result_text)

        except Exception as e:
            logger.error(f"Graph execution failed: {e}", exc_info=True)
            raise

    def stop(self):
        """Clean up MCP client connections"""
        try:
            if self.mcp_client:
                # MCP client cleanup if needed
                pass
        except Exception as e:
            logger.warning(f"Error during cleanup: {e}")


class JobAnalysisResult:
    """Result wrapper for job analysis

    This maintains compatibility with the CrewAI interface.
    """

    def __init__(self, result: str):
        self.raw_output = result
        self.result = result

    def __str__(self):
        return self.result
