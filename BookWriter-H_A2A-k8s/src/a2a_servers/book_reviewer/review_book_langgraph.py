"""Book Reviewer LangGraph Implementation - Migrated from CrewAI

This module implements the book review workflow using LangGraph state machines.
"""

import logging
import os
import sys
from pathlib import Path
from typing import Any, Literal, Annotated
from typing_extensions import TypedDict

from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, AnyMessage, ToolMessage, RemoveMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langgraph.store.base import BaseStore

from .persistence import (
    get_checkpointer,
    get_store,
    get_memory_namespace,
    MEMORY_NAMESPACE,
)
from ..langgraph_memory_tracing import create_traced_store

# Add parent directories to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

logger = logging.getLogger(__name__)
load_dotenv()


class GraphState(TypedDict):
    """State definition for the book review workflow."""

    messages: Annotated[list[AnyMessage], add_messages]
    book_data: dict[str, Any]
    final_review: str | None
    iteration_count: int  # Track loop iterations to prevent infinite loops
    memories: list[dict]  # Long-term memories retrieved from store


class ReviewBookGraph:
    """LangGraph-based book review workflow."""

    def __init__(self, llm=None, mcp_server_url=None):
        """Initialize the ReviewBookGraph.

        Args:
            llm: Optional LLM instance. If not provided, creates ChatOpenAI.
            mcp_server_url: MCP server URL. If not provided, uses env variable.
        """
        load_dotenv()

        # Configure LLM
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
                temperature=os.environ.get("TEMPERATURE", 0.7),
                model_name=model_name,
                top_p=os.environ.get("TOP_P", 0.3),
            )

        # MCP server configuration
        self.mcp_server_url = mcp_server_url or os.environ.get(
            "MCP_SERVER_URL", "http://127.0.0.1:8150/sse"
        )

        # Load configuration
        self.config = self._load_config()

        # MCP tools will be loaded asynchronously
        self.mcp_client = None
        self.all_mcp_tools = []
        self.mcp_tools = []
        self.llm_with_tools = None

        # Graph will be built after tools are loaded
        self.graph = None

        # Persistence components will be initialized asynchronously
        # get_checkpointer() is now an async context manager
        self.checkpointer = None
        
        # Get base store and wrap with TracedStore for Langfuse tracing
        base_store = get_store()
        self.store = create_traced_store(
            base_store=base_store,
            agent_name="book_reviewer",
            store_type="sqlite",
        )
        if self.store:
            logger.info("Long-term memory store initialized with Langfuse tracing")
        else:
            logger.warning("Long-term memory store not available")

    def _load_config(self) -> dict:
        """Load agent and task configuration from YAML files."""
        import yaml

        config_dir = Path(__file__).parent / "config"

        with open(config_dir / "agents.yaml", "r", encoding="utf-8") as f:
            agents_config = yaml.safe_load(f)

        with open(config_dir / "tasks.yaml", "r", encoding="utf-8") as f:
            tasks_config = yaml.safe_load(f)

        # Extract max_iter for recursion_limit
        agent_config = agents_config.get("editor", {})
        self.max_iter = agent_config.get("max_iter", 5)

        return {
            "agent": agent_config,
            "task": tasks_config.get("review_book", {}),
        }

    async def _load_mcp_tools(self):
        """Load MCP tools asynchronously."""
        try:
            from langchain_mcp_adapters.client import MultiServerMCPClient

            server_config = {
                "book_reviewer_mcp": {
                    "url": self.mcp_server_url,
                    "transport": "sse",
                }
            }

            logger.info(f"Loading MCP tools from {self.mcp_server_url}")
            self.mcp_client = MultiServerMCPClient(server_config)
            self.all_mcp_tools = await self.mcp_client.get_tools()

            # Filter tools for book review
            self._filter_tools_for_book_review()

            # Bind tools to LLM
            if self.mcp_tools:
                self.llm_with_tools = self.llm.bind_tools(self.mcp_tools)
                logger.info(f"Loaded {len(self.mcp_tools)} MCP tools for book review")
            else:
                self.llm_with_tools = self.llm
                logger.warning("No MCP tools loaded, using LLM without tools")

        except Exception as e:
            logger.error(f"Error loading MCP tools: {e}")
            self.llm_with_tools = self.llm
            self.mcp_tools = []

    def _filter_tools_for_book_review(self):
        """Filter tools relevant for book review."""
        allowed_tools = [
            "count_book_words",
            "extract_book_keywords",
            "analyze_book_quality",
            "validate_book_markdown",
        ]

        self.mcp_tools = [
            tool for tool in self.all_mcp_tools if tool.name in allowed_tools
        ]

        logger.info(
            f"Filtered to {len(self.mcp_tools)} tools: {[t.name for t in self.mcp_tools]}"
        )

    def _read_long_term_memory(self, state: GraphState, store: BaseStore) -> list[dict]:
        """Read long-term memories from the store.
        
        Args:
            state: Current graph state
            store: The memory store
            
        Returns:
            List of memory items
        """
        if not store:
            return []
        
        try:
            # Search for relevant memories based on book topic/title
            book_data = state.get("book_data", {})
            query = f"{book_data.get('topic', '')} {book_data.get('title', '')}"
            
            # Search in the project-wide namespace
            results = store.search(MEMORY_NAMESPACE, query=query, limit=5)
            memories = [{"key": item.key, "value": item.value} for item in results]
            
            if memories:
                logger.info(f"Retrieved {len(memories)} long-term memories")
            return memories
        except Exception as e:
            logger.warning(f"Error reading long-term memory: {e}")
            return []

    def _write_long_term_memory(self, state: GraphState, store: BaseStore) -> None:
        """Write important information to long-term memory.
        
        Extracts key insights from the review and stores them for future use.
        
        Args:
            state: Current graph state containing the final review
            store: The memory store
        """
        if not store:
            return
        
        try:
            book_data = state.get("book_data", {})
            final_review = state.get("final_review", "")
            
            if not final_review:
                return
            
            # Store review summary as a memory
            title = book_data.get("title", "unknown")
            memory_key = f"review:{title.replace(' ', '_').lower()}"
            
            memory_value = {
                "type": "book_review",
                "title": title,
                "topic": book_data.get("topic", ""),
                "review_summary": final_review[:500] if len(final_review) > 500 else final_review,
                "chapter_count": book_data.get("chapter_count", 0),
            }
            
            store.put(MEMORY_NAMESPACE, memory_key, memory_value)
            logger.info(f"Stored review memory for: {title}")
        except Exception as e:
            logger.warning(f"Error writing long-term memory: {e}")

    def _create_review_prompt(self, book_data: dict) -> str:
        """Create the review prompt from configuration and book data.

        Args:
            book_data: Dictionary containing book information

        Returns:
            Formatted prompt string
        """
        # Get agent backstory and task description
        agent_role = self.config["agent"].get("role", "").strip()
        agent_goal = self.config["agent"].get("goal", "").strip()
        agent_backstory = self.config["agent"].get("backstory", "").strip()
        task_description = self.config["task"].get("description", "").strip()
        task_expected_output = self.config["task"].get("expected_output", "").strip()

        # Format chapters content for prompt
        chapters = book_data.get("chapters", "")
        if isinstance(chapters, str):
            # Already a formatted string (from orchestrator)
            chapters_text = chapters
        elif isinstance(chapters, list):
            # List of chapter dicts
            chapters_text = "\n\n".join(
                [f"## Chapter: {ch['title']}\n\n{ch['content']}" for ch in chapters]
            )
        else:
            chapters_text = ""

        # Format task description with book data
        formatted_task = task_description.format(
            topic=book_data.get("topic", ""),
            title=book_data.get("title", ""),
            chapter_count=book_data.get("chapter_count", 0),
            book_outline=book_data.get("book_outline", ""),
            goal=book_data.get("goal", ""),
            chapters=chapters_text,
            book_file_path=book_data.get(
                "book_file_path", "[Book content provided inline]"
            ),
        )

        # Format agent goal with book data
        formatted_goal = agent_goal.format(
            topic=book_data.get("topic", ""),
            title=book_data.get("title", ""),
            chapter_count=book_data.get("chapter_count", 0),
            goal=book_data.get("goal", ""),
            book_file_path=book_data.get(
                "book_file_path", "[Book content provided inline]"
            ),
        )

        # Combine into comprehensive prompt
        prompt = f"""# Your Role
{agent_role}

# Your Goal
{formatted_goal}

# Your Background
{agent_backstory}

# Task to Execute
{formatted_task}

# Expected Output Format
{task_expected_output}

Please execute the book review systematically following the protocol described above.
"""

        return prompt

    def _agent_node(self, state: GraphState, store: BaseStore) -> dict:
        """Agent node: Calls LLM to execute the review or process tool results.

        Args:
            state: Current graph state
            store: Long-term memory store (injected by LangGraph)

        Returns:
            Updated state with new messages
        """
        # Increment iteration count
        current_iteration = state.get("iteration_count", 0) + 1

        # First call: create the review prompt and read long-term memory
        if not state.get("messages"):
            book_data = state["book_data"]
            
            # Read long-term memories
            memories = self._read_long_term_memory(state, store)
            
            # Create prompt with memory context
            prompt = self._create_review_prompt(book_data)
            
            # Add memory context to prompt if available
            if memories:
                memory_context = "\n\n# Previous Review Insights (Long-term Memory)\n"
                for mem in memories:
                    memory_context += f"- {mem.get('key', '')}: {mem.get('value', {}).get('review_summary', '')[:200]}...\n"
                prompt = memory_context + "\n" + prompt
            
            messages = [HumanMessage(content=prompt)]
            logger.info(f"Created initial review prompt with {len(memories)} memories")
        else:
            # Subsequent calls: use existing messages, cleaning orphan tool_calls
            messages = self._clean_orphan_tool_calls(state["messages"])
            memories = state.get("memories", [])
            logger.info(
                f"Processing with {len(messages)} messages (iteration {current_iteration})"
            )

        # Call LLM with tools
        response = self.llm_with_tools.invoke(messages)
        logger.info(
            f"LLM response received, has_tool_calls={hasattr(response, 'tool_calls') and bool(response.tool_calls)}"
        )

        return {"messages": [response], "iteration_count": current_iteration, "memories": memories if 'memories' in dir() else []}

    def _clean_orphan_tool_calls(self, messages: list) -> list:
        """Remove AIMessages with tool_calls that lack matching ToolMessages.

        The LLM API rejects requests where a tool_calls message isn't followed
        by corresponding tool result messages. This can happen when MCP tools
        fail silently or when the ToolNode doesn't produce results for all calls.
        """
        if not messages:
            return messages

        # Collect all tool_call_ids that have matching ToolMessages
        responded_ids = set()
        for m in messages:
            if isinstance(m, ToolMessage) and hasattr(m, 'tool_call_id'):
                responded_ids.add(m.tool_call_id)

        cleaned = []
        for m in messages:
            if isinstance(m, AIMessage) and hasattr(m, 'tool_calls') and m.tool_calls:
                # Check if ALL tool_calls in this message have responses
                orphan = any(
                    tc.get('id', '') not in responded_ids
                    for tc in m.tool_calls
                )
                if orphan:
                    logger.warning(
                        f"Removing AIMessage with orphan tool_calls: "
                        f"{[tc.get('name','?') for tc in m.tool_calls]}"
                    )
                    continue
            cleaned.append(m)

        if len(cleaned) < len(messages):
            logger.info(f"Cleaned {len(messages) - len(cleaned)} orphan tool_call messages")
        return cleaned

    def _should_continue(self, state: GraphState) -> Literal["tools", "format_output"]:
        """Decide whether to call tools or format output.

        Args:
            state: Current graph state

        Returns:
            Next node name
        """
        # Check iteration limit first (prevents RecursionError)
        current_iteration = state.get("iteration_count", 0)
        if current_iteration >= self.max_iter:
            logger.warning(
                f"⚠️  Reached max iterations ({self.max_iter}), stopping tool calls and formatting output"
            )
            return "format_output"

        messages = state.get("messages", [])
        if not messages:
            logger.info("No messages, going to format_output")
            return "format_output"

        last_message = messages[-1]

        # Check if there are tool calls
        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            logger.info(f"Tool calls detected: {len(last_message.tool_calls)} tools")
            return "tools"

        logger.info("No tool calls, going to format_output")
        return "format_output"

    def _format_output_node(self, state: GraphState, store: BaseStore) -> dict:
        """Format the final output from agent's response and write to long-term memory.

        Args:
            state: Current graph state
            store: Long-term memory store (injected by LangGraph)

        Returns:
            Updated state with final review
        """
        messages = state.get("messages", [])

        # Get the last AI message
        ai_messages = [m for m in messages if isinstance(m, AIMessage)]
        if not ai_messages:
            logger.warning("No AI messages found, returning empty review")
            return {"final_review": "No review generated"}

        last_message = ai_messages[-1]
        review_content = last_message.content

        logger.info(f"Formatted review output ({len(review_content)} characters)")

        # Create updated state with final review
        updated_state = {"final_review": review_content}
        
        # Write to long-term memory
        full_state = {**state, **updated_state}
        self._write_long_term_memory(full_state, store)

        return updated_state

    def _build_graph(self) -> StateGraph:
        """Build the LangGraph state machine.

        Returns:
            Compiled StateGraph with short-term (checkpointer) and long-term (store) memory
        """
        graph_builder = StateGraph(GraphState)

        # Add nodes
        graph_builder.add_node("agent", self._agent_node)

        if self.mcp_tools:
            # Only add tools node if we have tools
            graph_builder.add_node("tools", ToolNode(self.mcp_tools))

        graph_builder.add_node("format_output", self._format_output_node)

        # Add edges
        graph_builder.add_edge(START, "agent")

        if self.mcp_tools:
            # With tools: agent can route to tools or format_output
            graph_builder.add_conditional_edges(
                "agent",
                self._should_continue,
                {"tools": "tools", "format_output": "format_output"},
            )
            # Tools always go back to agent
            graph_builder.add_edge("tools", "agent")
        else:
            # Without tools: agent goes directly to format_output
            graph_builder.add_edge("agent", "format_output")

        graph_builder.add_edge("format_output", END)

        # Compile with:
        # - checkpointer: Short-term memory (thread-scoped state persistence)
        # - store: Long-term memory (cross-thread shared memory with embeddings)
        graph = graph_builder.compile(
            checkpointer=self.checkpointer,
            store=self.store,
        )

        logger.info("Graph built with short-term (checkpointer) and long-term (store) memory")
        return graph

    async def kickoff_async(self, inputs: dict) -> Any:
        """Execute the book review workflow.

        Args:
            inputs: Dictionary with book data (topic, title, book_outline, etc.)

        Returns:
            Review result object with raw and final_review attributes
        """
        # Load MCP tools if not already loaded
        if self.llm_with_tools is None:
            await self._load_mcp_tools()

        # Use async context manager for checkpointer to keep connection alive
        async with get_checkpointer() as checkpointer:
            self.checkpointer = checkpointer
            logger.info("Async checkpointer initialized")

            # Build graph if not already built
            if self.graph is None:
                self.graph = self._build_graph()

            # Create initial state
            initial_state = {
                "messages": [],
                "book_data": inputs,
                "final_review": None,
                "iteration_count": 0,
                "memories": [],  # Long-term memories will be populated by agent node
            }

            # Configure thread for checkpointing and recursion limit
            # Note: recursion_limit is kept as a safety net (2x max_iter)
            # Primary control is via iteration_count in _should_continue
            config = {
                "configurable": {
                    "thread_id": f"book_review_{inputs.get('title', 'unknown')}"
                },
                "recursion_limit": self.max_iter * 2
                + 10,  # Safety margin (won't normally hit this)
            }

            logger.info(f"Starting book review for: {inputs.get('title', 'Unknown')}")

            # Execute the graph
            final_state = await self.graph.ainvoke(initial_state, config)

            # Create result object compatible with CrewAI return format
            class ReviewResult:
                def __init__(self, review_text):
                    self.raw = review_text
                    self.final_review = review_text

            result = ReviewResult(final_state.get("final_review", ""))

            logger.info("Book review completed")
            return result

    def stop(self) -> None:
        """Clean up resources."""
        try:
            if hasattr(self, "mcp_client") and self.mcp_client:
                # MCP client cleanup if needed
                pass
        except Exception:
            # Silently handle cleanup errors
            pass
