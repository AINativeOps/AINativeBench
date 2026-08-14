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
from langgraph.store.base import BaseStore
from langchain_core.messages import HumanMessage, AIMessage, AnyMessage

from .persistence import (
    get_checkpointer,
    get_store,
    MEMORY_NAMESPACE,
)
from ..langgraph_memory_tracing import create_traced_store
import yaml

load_dotenv()
logger = logging.getLogger(__name__)


class GraphState(TypedDict):
    """State definition for job analysis graph"""

    messages: Annotated[list[AnyMessage], add_messages]
    job_data: dict[str, Any]
    final_result: str | None
    iteration_count: int  # Track loop iterations to prevent infinite loops
    memories: list[dict]  # Long-term memories retrieved from store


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

        # Persistence components will be initialized asynchronously
        # get_checkpointer() is now an async context manager
        self.checkpointer = None
        
        # Get base store and wrap with TracedStore for Langfuse tracing
        base_store = get_store()
        self.store = create_traced_store(
            base_store=base_store,
            agent_name="job_analysis",
            store_type="sqlite",
        )
        if self.store:
            logger.info("Long-term memory store initialized with Langfuse tracing")
        else:
            logger.warning("Long-term memory store not available")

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

    def _read_long_term_memory(self, state: GraphState, store: BaseStore) -> list[dict]:
        """Read long-term memories from the store."""
        if not store:
            return []
        try:
            job_data = state.get("job_data", {})
            query = f"{job_data.get('job_title', '')} {job_data.get('company_name', '')}"
            results = store.search(MEMORY_NAMESPACE, query=query, limit=5)
            memories = [{"key": item.key, "value": item.value} for item in results]
            if memories:
                logger.info(f"Retrieved {len(memories)} long-term memories")
            return memories
        except Exception as e:
            logger.warning(f"Error reading long-term memory: {e}")
            return []

    def _write_long_term_memory(self, state: GraphState, store: BaseStore) -> None:
        """Write important information to long-term memory."""
        if not store:
            return
        try:
            job_data = state.get("job_data", {})
            final_result = state.get("final_result", "")
            if not final_result:
                return
            job_title = job_data.get("job_title", "unknown")
            memory_key = f"job:{job_title.replace(' ', '_').lower()}"
            memory_value = {
                "type": "job_analysis",
                "job_title": job_title,
                "company": job_data.get("company_name", ""),
                "analysis_summary": final_result[:500] if len(final_result) > 500 else final_result,
            }
            store.put(MEMORY_NAMESPACE, memory_key, memory_value)
            logger.info(f"Stored job analysis memory for: {job_title}")
        except Exception as e:
            logger.warning(f"Error writing long-term memory: {e}")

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

    def _agent_node(self, state: GraphState, store: BaseStore) -> dict:
        """Agent node: Invoke LLM for job analysis

        Args:
            state: Current graph state
            store: Long-term memory store (injected by LangGraph)

        Returns:
            Updated state with new messages
        """
        # Increment iteration count
        current_iteration = state.get("iteration_count", 0) + 1

        # First call: create initial prompt and read long-term memory
        if not state.get("messages"):
            job_data = state["job_data"]
            memories = self._read_long_term_memory(state, store)
            prompt = self._create_analysis_prompt(job_data)
            if memories:
                memory_context = "\n\n# Previous Analysis Insights (Long-term Memory)\n"
                for mem in memories:
                    memory_context += f"- {mem.get('value', {}).get('analysis_summary', '')[:200]}...\n"
                prompt = memory_context + "\n" + prompt
            messages = [HumanMessage(content=prompt)]
            logger.info(f"Created initial analysis prompt with {len(memories)} memories")
        else:
            # Subsequent calls: use message history
            messages = state["messages"]
            memories = state.get("memories", [])
            logger.info(
                f"Processing with {len(messages)} messages (iteration {current_iteration})"
            )

        # Invoke LLM with tools
        response = self.llm_with_tools.invoke(messages)

        return {"messages": [response], "iteration_count": current_iteration, "memories": memories if 'memories' in dir() else []}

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

    def _format_output_node(self, state: GraphState, store: BaseStore) -> dict:
        """Format the final output from agent response and write to long-term memory

        Args:
            state: Current graph state
            store: Long-term memory store (injected by LangGraph)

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

        # Write to long-term memory
        updated_state = {"final_result": result}
        full_state = {**state, **updated_state}
        self._write_long_term_memory(full_state, store)

        return updated_state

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

        # Compile with:
        # - checkpointer: Short-term memory (thread-scoped state persistence)
        # - store: Long-term memory (cross-thread shared memory with embeddings)
        return graph_builder.compile(
            checkpointer=self.checkpointer,
            store=self.store,
        )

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

        # Use async context manager for checkpointer to keep connection alive
        async with get_checkpointer() as checkpointer:
            self.checkpointer = checkpointer
            logger.info("Async checkpointer initialized")

            # Build graph with current checkpointer
            self.graph = self._build_graph()
            logger.info("Graph built successfully")

            # Prepare initial state
            initial_state = {
                "messages": [],
                "job_data": inputs,
                "final_result": None,
                "iteration_count": 0,
                "memories": [],  # Long-term memories will be populated by agent node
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
