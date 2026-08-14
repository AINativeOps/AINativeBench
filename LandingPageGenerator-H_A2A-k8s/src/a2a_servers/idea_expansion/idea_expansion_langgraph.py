"""LangGraph implementation for Idea Expansion"""

import logging
import os
from typing import Any, Annotated, Literal
from typing_extensions import TypedDict

import yaml
from dotenv import load_dotenv
from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langgraph.store.base import BaseStore

from .persistence import (
    get_checkpointer,
    get_store,
    MEMORY_NAMESPACE,
)
from ..langgraph_memory_tracing import create_traced_store

load_dotenv()
logger = logging.getLogger(__name__)


class GraphState(TypedDict):
    """State definition for the Idea Expansion graph"""

    messages: Annotated[list[AnyMessage], add_messages]
    idea: str
    final_output: str | None
    iteration_count: int  # Track iteration count to prevent RecursionError
    memories: list[dict]  # Long-term memories retrieved from store


class IdeaExpansionGraph:
    """LangGraph-based Idea Expansion implementation"""

    def __init__(self, llm=None, mcp_server_url=None):
        """
        Initialize the Idea Expansion graph

        Args:
            llm: Optional LLM instance to use
            mcp_server_url: Optional MCP server URL
        """
        # Load configuration
        self.config = self._load_config()

        # Initialize LLM
        if llm:
            self.llm = llm
        else:
            # Process model name: remove "openai/" prefix if present
            model_name = os.environ.get("MODEL_NAME", "gpt-4")
            if "/" in model_name:
                model_name = model_name.split("/", 1)[1]

            self.llm = ChatOpenAI(
                openai_api_base=os.environ.get(
                    "OPENAI_API_BASE", "https://api.openai.com/v1"
                ),
                openai_api_key=os.environ.get("OPENAI_API_KEY"),
                temperature=float(os.environ.get("TEMPERATURE", 0.7)),
                model_name=model_name,
                top_p=float(os.environ.get("TOP_P", 0.3)),
            )

        # MCP configuration
        self.mcp_server_url = mcp_server_url or os.environ.get(
            "MCP_SERVER_URL", "http://127.0.0.1:8150/sse"
        )

        # Tools will be loaded asynchronously
        self.mcp_client = None
        self.all_mcp_tools = []
        self.mcp_tools = []
        self.llm_with_tools = self.llm

        # Graph will be built after tools are loaded
        self.graph = None

        # Persistence components will be initialized asynchronously
        # get_checkpointer() is now an async context manager
        self.checkpointer = None
        
        # Get base store and wrap with TracedStore for Langfuse tracing
        base_store = get_store()
        self.store = create_traced_store(
            base_store=base_store,
            agent_name="idea_expansion",
            store_type="sqlite",
        )
        if self.store:
            logger.info("Long-term memory store initialized with Langfuse tracing")
        else:
            logger.warning("Long-term memory store not available")

    def _load_config(self) -> dict:
        """Load agent and task configurations from YAML files"""
        config_dir = os.path.join(os.path.dirname(__file__), "config")

        with open(os.path.join(config_dir, "agents.yaml"), "r") as f:
            agents_config = yaml.safe_load(f)

        with open(os.path.join(config_dir, "tasks.yaml"), "r") as f:
            tasks_config = yaml.safe_load(f)

        agent_config = agents_config["idea_analyst"]

        # Extract max_iter for LangGraph recursion_limit mapping
        # According to MULTI_FRAMEWORK_RETRY_GUIDE.md, LangGraph uses recursion_limit
        self.max_iter = agent_config.get(
            "max_iter", 6
        )  # Default matches config/agents.yaml
        logger.info(
            f"Agent max_iter configured: {self.max_iter} (will map to recursion_limit)"
        )

        return {
            "agent": agent_config,
            "task": tasks_config["expand_and_refine_idea_task"],
        }

    def _create_evaluation_prompt(self, idea: str) -> str:
        """
        Create the evaluation prompt from configuration

        Args:
            idea: The user's product idea

        Returns:
            Formatted prompt string
        """
        agent_config = self.config["agent"]
        task_config = self.config["task"]

        # Build agent context
        agent_context = f"""You are a {agent_config['role']}.

Goal: {agent_config['goal']}

Background: {agent_config['backstory']}"""

        # Format task description with the idea
        task_description = task_config["description"].format(idea=idea)

        # Combine into full prompt
        prompt = f"""{agent_context}

Task:
{task_description}

Expected Output: {task_config['expected_output']}"""

        return prompt

    def _agent_node(self, state: GraphState, store: BaseStore) -> dict:
        """
        Agent node: Invokes the LLM to expand the idea

        Args:
            state: Current graph state
            store: Long-term memory store (injected by LangGraph)

        Returns:
            Updated state with new messages and incremented iteration_count
        """
        # Increment iteration count (as per langgraph_iteration_limit_guide.md)
        current_iteration = state.get("iteration_count", 0) + 1
        logger.info(f"Processing iteration {current_iteration}/{self.max_iter}")

        # First call: create the initial prompt and read long-term memory
        if not state.get("messages"):
            idea = state["idea"]
            memories = self._read_long_term_memory(state, store)
            prompt = self._create_evaluation_prompt(idea)
            if memories:
                memory_context = "\n\n# Previous Insights (Long-term Memory)\n"
                for mem in memories:
                    memory_context += f"- {mem.get('value', {}).get('expansion_summary', '')[:200]}...\n"
                prompt = memory_context + "\n" + prompt
            messages = [HumanMessage(content=prompt)]
        else:
            # Subsequent calls: use existing messages, cleaning orphan tool_calls
            messages = self._clean_orphan_tool_calls(state["messages"])
            memories = state.get("memories", [])

        # Invoke LLM with tools
        response = self.llm_with_tools.invoke(messages)

        # CRITICAL: Must return iteration_count to update state
        return {"messages": [response], "iteration_count": current_iteration, "memories": memories if 'memories' in dir() else []}

    def _clean_orphan_tool_calls(self, messages: list) -> list:
        """Remove AIMessages with tool_calls that lack matching ToolMessages."""
        if not messages:
            return messages
        responded_ids = set()
        for m in messages:
            if isinstance(m, ToolMessage) and hasattr(m, 'tool_call_id'):
                responded_ids.add(m.tool_call_id)
        cleaned = []
        for m in messages:
            if isinstance(m, AIMessage) and hasattr(m, 'tool_calls') and m.tool_calls:
                if any(tc.get('id', '') not in responded_ids for tc in m.tool_calls):
                    continue
            cleaned.append(m)
        if len(cleaned) < len(messages):
            logger.info(f"Cleaned {len(messages) - len(cleaned)} orphan tool_call messages")
        return cleaned

    def _should_continue(self, state: GraphState) -> Literal["tools", "format_output"]:
        """
        Conditional edge: Determine whether to call tools or format output

        Args:
            state: Current graph state

        Returns:
            Next node to execute
        """
        # CRITICAL: Check iteration count FIRST (before tool_calls)
        # Reference: langgraph_iteration_limit_guide.md Step 3
        current_iteration = state.get("iteration_count", 0)
        if current_iteration >= self.max_iter:
            logger.warning(
                f"⚠️  Reached max iterations ({current_iteration}/{self.max_iter}), "
                f"stopping tool calls and formatting output"
            )
            return "format_output"  # Gracefully stop, avoid RecursionError

        messages = state.get("messages", [])
        if not messages:
            return "format_output"

        last_message = messages[-1]

        # Check if the last message has tool calls
        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            logger.info(
                f"Tool calls detected: {[tc['name'] for tc in last_message.tool_calls]}"
            )
            return "tools"

        logger.info("No tool calls, proceeding to format output")
        return "format_output"

    def _format_output_node(self, state: GraphState, store: BaseStore) -> dict:
        """
        Format output node: Extract the final expanded idea and write to long-term memory

        Args:
            state: Current graph state
            store: Long-term memory store (injected by LangGraph)

        Returns:
            Updated state with final output
        """
        messages = state.get("messages", [])

        # Get the last AI message
        ai_messages = [m for m in messages if isinstance(m, AIMessage)]
        if not ai_messages:
            logger.warning("No AI messages found in state")
            return {"final_output": "Error: No response generated"}

        last_message = ai_messages[-1]
        content = last_message.content

        logger.info(f"Final output extracted: {len(content)} characters")
        
        # Write to long-term memory
        updated_state = {"final_output": content}
        full_state = {**state, **updated_state}
        self._write_long_term_memory(full_state, store)
        
        return updated_state

    async def _load_mcp_tools(self):
        """Load MCP tools from the server"""
        try:
            from langchain_mcp_adapters.client import MultiServerMCPClient

            server_config = {
                "idea_expansion_mcp": {
                    "url": self.mcp_server_url,
                    "transport": "sse",
                }
            }

            logger.info(f"Loading MCP tools from {self.mcp_server_url}")
            self.mcp_client = MultiServerMCPClient(server_config)
            self.all_mcp_tools = await self.mcp_client.get_tools()

            logger.info(f"Loaded {len(self.all_mcp_tools)} MCP tools")

            # Filter tools for idea expansion
            self._filter_tools_for_idea_expansion()

        except Exception as e:
            logger.warning(f"Failed to load MCP tools: {e}")
            self.mcp_tools = []

    def _filter_tools_for_idea_expansion(self):
        """Filter and configure tools for idea expansion"""
        # Define allowed tools for idea expansion
        allowed_tools = [
            "bocha_websearch_tool",
        ]

        self.mcp_tools = [
            tool for tool in self.all_mcp_tools if tool.name in allowed_tools
        ]

        logger.info(
            f"Filtered to {len(self.mcp_tools)} tools: {[t.name for t in self.mcp_tools]}"
        )

        # Bind tools to LLM
        if self.mcp_tools:
            self.llm_with_tools = self.llm.bind_tools(self.mcp_tools)
            logger.info("Tools bound to LLM")
        else:
            logger.warning("No tools available, LLM will work without tools")
            self.llm_with_tools = self.llm

    def _read_long_term_memory(self, state: GraphState, store: BaseStore) -> list[dict]:
        """Read long-term memories from the store."""
        if not store:
            return []
        try:
            idea = state.get("idea", "")
            results = store.search(MEMORY_NAMESPACE, query=idea, limit=5)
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
            idea = state.get("idea", "")
            final_output = state.get("final_output", "")
            if not final_output:
                return
            memory_key = f"idea:{idea[:50].replace(' ', '_').lower()}"
            memory_value = {
                "type": "idea_expansion",
                "idea": idea[:200],
                "expansion_summary": final_output[:500] if len(final_output) > 500 else final_output,
            }
            store.put(MEMORY_NAMESPACE, memory_key, memory_value)
            logger.info(f"Stored idea expansion memory")
        except Exception as e:
            logger.warning(f"Error writing long-term memory: {e}")

    def _build_graph(self) -> StateGraph:
        """
        Build the LangGraph state graph

        Returns:
            Compiled state graph
        """
        graph_builder = StateGraph(GraphState)

        # Add nodes
        graph_builder.add_node("agent", self._agent_node)

        # Only add tools node if we have tools
        if self.mcp_tools:
            graph_builder.add_node("tools", ToolNode(self.mcp_tools))

        graph_builder.add_node("format_output", self._format_output_node)

        # Add edges
        graph_builder.add_edge(START, "agent")

        if self.mcp_tools:
            # Conditional edge: agent can go to tools or format_output
            graph_builder.add_conditional_edges(
                "agent",
                self._should_continue,
                {"tools": "tools", "format_output": "format_output"},
            )
            # After tools, go back to agent
            graph_builder.add_edge("tools", "agent")
        else:
            # No tools: agent goes directly to format_output
            graph_builder.add_edge("agent", "format_output")

        # format_output goes to END
        graph_builder.add_edge("format_output", END)

        # Compile with:
        # - checkpointer: Short-term memory (thread-scoped state persistence)
        # - store: Long-term memory (cross-thread shared memory with embeddings)
        compiled_graph = graph_builder.compile(
            checkpointer=self.checkpointer,
            store=self.store,
        )

        logger.info("Graph built with short-term (checkpointer) and long-term (store) memory")
        return compiled_graph

    async def kickoff_async(self, inputs: dict) -> Any:
        """
        Execute the idea expansion graph

        Args:
            inputs: Dictionary containing 'idea' field

        Returns:
            Result object with the expanded idea
        """
        # Load MCP tools if not already loaded
        if self.llm_with_tools == self.llm and self.mcp_tools == []:
            await self._load_mcp_tools()

        idea = inputs.get("idea", "")

        # Use async context manager for checkpointer to keep connection alive
        async with get_checkpointer() as checkpointer:
            self.checkpointer = checkpointer
            logger.info("Async checkpointer initialized")

            # Build graph with current checkpointer
            self.graph = self._build_graph()

            # Create initial state (must include iteration_count: 0)
            initial_state = {
                "messages": [],
                "idea": idea,
                "final_output": None,
                "iteration_count": 0,  # Initialize to 0 (langgraph_iteration_limit_guide.md)
                "memories": [],  # Long-term memories will be populated by agent node
            }

            # Invoke graph
            logger.info(f"Executing graph for idea: {idea[:100]}...")

            # Set recursion_limit with safety margin (langgraph_iteration_limit_guide.md)
            # Formula: max_iter * 2 + 10 (as fallback protection)
            recursion_limit = self.max_iter * 2 + 10
            config = {
                "configurable": {"thread_id": f"idea_{hash(idea) % 10000}"},
                "recursion_limit": recursion_limit,  # Safety net, normally won't trigger
            }

            logger.info(
                f"LangGraph iteration control: max_iter={self.max_iter}, "
                f"recursion_limit={recursion_limit} (safety margin)"
            )
            final_state = await self.graph.ainvoke(initial_state, config)

            # Create result object
            class Result:
                def __init__(self, output):
                    self.pydantic = output
                    self.output = output

                def __str__(self):
                    return str(self.output)

            expanded_idea = final_state.get("final_output", "")
            return Result(expanded_idea)

    def stop(self):
        """Clean up resources"""
        try:
            if self.mcp_client:
                # MCP client cleanup if needed
                pass
        except Exception as e:
            logger.warning(f"Error during cleanup: {e}")
