"""Topic Analyzer LangGraph Implementation"""

import json
import logging
import os
from typing import Any, Literal, Annotated
from typing_extensions import TypedDict
from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, AnyMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langgraph.store.base import BaseStore
from langchain_mcp_adapters.client import MultiServerMCPClient

from .persistence import (
    get_checkpointer,
    get_store,
    MEMORY_NAMESPACE,
)
from ..langgraph_memory_tracing import create_traced_store
from starlette.middleware.base import BaseHTTPMiddleware
from opentelemetry import context as otel_context
from opentelemetry.propagate import extract
import yaml

logger = logging.getLogger(__name__)
load_dotenv()


class GraphState(TypedDict):
    """State for the topic analyzer graph"""

    messages: Annotated[list[AnyMessage], add_messages]
    topic: str
    analysis_result: dict[str, Any] | None
    iteration_count: int  # Track loop iterations to prevent infinite loops
    memories: list[dict]  # Long-term memories retrieved from store


class TopicAnalyzerGraph:
    """LangGraph-based topic analyzer"""

    def __init__(self, llm=None, mcp_server_url=None):
        """Initialize the topic analyzer graph

        Args:
            llm: Optional LLM to use. If not provided, creates default ChatOpenAI
            mcp_server_url: Optional MCP server URL. If not provided, uses environment variable
        """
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
        self.mcp_server_url = mcp_server_url or os.environ.get(
            "MCP_SERVER_URL", "http://127.0.0.1:8150/sse"
        )
        self.config = self._load_config()
        self.mcp_client = None
        self.all_mcp_tools = []
        self.mcp_tools = []
        self.llm_with_tools = None
        self.graph = None

        # Persistence components will be initialized asynchronously
        # get_checkpointer() is now an async context manager
        self.checkpointer = None
        
        # Get base store and wrap with TracedStore for Langfuse tracing
        base_store = get_store()
        self.store = create_traced_store(
            base_store=base_store,
            agent_name="topic_analyzer",
            store_type="sqlite",
        )
        if self.store:
            logger.info("Long-term memory store initialized with Langfuse tracing")
        else:
            logger.warning("Long-term memory store not available")
        logger.info("TopicAnalyzerGraph initialized")

    def _load_config(self) -> dict:
        """Load agent and task configurations from YAML files"""
        config_dir = os.path.join(os.path.dirname(__file__), "config")
        with open(os.path.join(config_dir, "agents.yaml"), "r") as f:
            agents_config = yaml.safe_load(f)
        with open(os.path.join(config_dir, "tasks.yaml"), "r") as f:
            tasks_config = yaml.safe_load(f)
        
        # Extract max_iter for recursion_limit (consistent with other servers)
        agent_config = agents_config.get("topic_analyst", {})
        self.max_iter = agent_config.get("max_iter", 10)
        logger.info(f"Configuration loaded successfully (max_iter={self.max_iter})")
        
        return {
            "agent": agent_config,
            "task": tasks_config.get("analyze_topic", {}),
        }

    async def _load_mcp_tools(self):
        """Load MCP tools from the server"""
        try:
            logger.info(f"Loading MCP tools from {self.mcp_server_url}")
            server_config = {
                "topic_analyzer_mcp": {"url": self.mcp_server_url, "transport": "sse"}
            }
            self.mcp_client = MultiServerMCPClient(server_config)
            self.all_mcp_tools = await self.mcp_client.get_tools()
            logger.info(f"Loaded {len(self.all_mcp_tools)} MCP tools")
            self._filter_tools_for_topic_analysis()
            if self.mcp_tools:
                self.llm_with_tools = self.llm.bind_tools(self.mcp_tools)
                logger.info(f"Bound {len(self.mcp_tools)} tools to LLM")
            else:
                self.llm_with_tools = self.llm
                logger.warning("No tools available, using LLM without tools")
        except Exception as e:
            logger.warning(f"Failed to load MCP tools: {e}")
            self.mcp_tools = []
            self.llm_with_tools = self.llm

    def _filter_tools_for_topic_analysis(self):
        """Filter MCP tools to only include those needed for topic analysis"""
        allowed_tools = ["keyword_extractor", "topic_complexity_analyzer"]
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
            topic = state.get("topic", "")
            results = store.search(MEMORY_NAMESPACE, query=topic, limit=5)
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
            topic = state.get("topic", "")
            analysis_result = state.get("analysis_result", {})
            if not analysis_result:
                return
            memory_key = f"topic:{topic[:50].replace(' ', '_').lower()}"
            memory_value = {
                "type": "topic_analysis",
                "topic": topic[:200],
                "insights_summary": analysis_result.get("insights", "")[:500],
                "complexity": analysis_result.get("complexity", ""),
            }
            store.put(MEMORY_NAMESPACE, memory_key, memory_value)
            logger.info(f"Stored topic analysis memory")
        except Exception as e:
            logger.warning(f"Error writing long-term memory: {e}")

    def _create_analysis_prompt(self, topic: str) -> str:
        """Create the analysis prompt from configuration and topic"""
        agent_role = self.config["agent"].get("role", "").strip()
        agent_goal = self.config["agent"].get("goal", "").strip()
        agent_backstory = self.config["agent"].get("backstory", "").strip()
        task_description = self.config["task"].get("description", "").strip()
        formatted_task = task_description.format(topic=topic)
        prompt = f"You are a {agent_role}.\n\n{agent_backstory}\n\nYour goal: {agent_goal}\n\nTask:\n{formatted_task}\n\nBegin your analysis of the topic: {topic}"
        return prompt

    def _agent_node(self, state: GraphState, store: BaseStore) -> dict:
        """Agent node: Invokes the LLM to analyze the topic"""
        # Increment iteration count
        current_iteration = state.get("iteration_count", 0) + 1
        
        if not state.get("messages"):
            topic = state["topic"]
            memories = self._read_long_term_memory(state, store)
            prompt = self._create_analysis_prompt(topic)
            if memories:
                memory_context = "\n\n# Previous Analysis Insights (Long-term Memory)\n"
                for mem in memories:
                    memory_context += f"- {mem.get('value', {}).get('insights_summary', '')[:200]}...\n"
                prompt = memory_context + "\n" + prompt
            messages = [HumanMessage(content=prompt)]
            logger.info(f"Created initial analysis prompt with {len(memories)} memories")
        else:
            messages = state["messages"]
            memories = state.get("memories", [])
            logger.info(
                f"Processing with {len(messages)} messages (iteration {current_iteration})"
            )
        response = self.llm_with_tools.invoke(messages)
        return {"messages": [response], "iteration_count": current_iteration, "memories": memories if 'memories' in dir() else []}

    def _should_continue(self, state: GraphState) -> Literal["tools", "format_output"]:
        """Determine whether to call tools or format output"""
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
        if hasattr(last_message, "tool_calls") and last_message.tool_calls:
            logger.info(
                f"Tool calls detected: {[tc['name'] for tc in last_message.tool_calls]}"
            )
            return "tools"
        logger.info("No tool calls, proceeding to format output")
        return "format_output"

    def _format_output_node(self, state: GraphState, store: BaseStore) -> dict:
        """Format the final output from the agent's analysis and write to long-term memory"""
        messages = state.get("messages", [])
        topic = state["topic"]
        ai_messages = [m for m in messages if isinstance(m, AIMessage)]
        if not ai_messages:
            logger.error("No AI messages found in state")
            return {
                "analysis_result": {
                    "insights": "Error: No analysis generated",
                    "keywords": [],
                    "complexity": "Unknown",
                }
            }
        last_message = ai_messages[-1]
        content = last_message.content
        insights = content if isinstance(content, str) else str(content)
        keywords = self._extract_keywords_from_analysis(insights)
        complexity = self._estimate_complexity(insights, topic)
        result = {"insights": insights, "keywords": keywords, "complexity": complexity}
        logger.info(
            f"Analysis completed with {len(keywords)} keywords, complexity: {complexity}"
        )
        
        # Write to long-term memory
        updated_state = {"analysis_result": result}
        full_state = {**state, **updated_state}
        self._write_long_term_memory(full_state, store)
        
        return updated_state

    def _extract_keywords_from_analysis(self, insights: str) -> list[str]:
        """Extract potential keywords from the analysis text"""
        keywords = []
        import re

        quoted = re.findall('"([^"]+)"', insights)
        keywords.extend(quoted)
        return keywords[:10]

    def _estimate_complexity(self, insights: str, topic: str) -> str:
        """Estimate topic complexity based on analysis length and content"""
        if not insights:
            return "Low"
        length = len(insights)
        if length > 1500:
            return "High"
        elif length > 800:
            return "Medium"
        else:
            return "Low"

    async def _build_graph(self) -> StateGraph:
        """Build the LangGraph state graph"""
        await self._load_mcp_tools()
        graph_builder = StateGraph(GraphState)
        graph_builder.add_node("agent", self._agent_node)
        if self.mcp_tools:
            graph_builder.add_node("tools", ToolNode(self.mcp_tools))
        graph_builder.add_node("format_output", self._format_output_node)
        graph_builder.add_edge(START, "agent")
        if self.mcp_tools:
            graph_builder.add_conditional_edges(
                "agent",
                self._should_continue,
                {"tools": "tools", "format_output": "format_output"},
            )
            graph_builder.add_edge("tools", "agent")
        else:
            graph_builder.add_edge("agent", "format_output")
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
        """Execute the graph with the given inputs

        Args:
            inputs: Dictionary containing 'topic'

        Returns:
            Object with 'pydantic' attribute containing the analysis result
        """
        topic = inputs.get("topic", "")
        if not topic:
            raise ValueError("'topic' is required in inputs")
        
        # Load MCP tools if not already loaded
        if self.llm_with_tools is None:
            await self._load_mcp_tools()

        # Use async context manager for checkpointer to keep connection alive
        async with get_checkpointer() as checkpointer:
            self.checkpointer = checkpointer
            logger.info("Async checkpointer initialized")

            # Build graph with current checkpointer
            self.graph = await self._build_graph()
            
            initial_state = {
                "messages": [],
                "topic": topic,
                "analysis_result": None,
                "iteration_count": 0,
                "memories": [],  # Long-term memories will be populated by agent node
            }
            # Note: recursion_limit is kept as a safety net (2x max_iter)
            # Primary control is via iteration_count in _should_continue
            config = {
                "configurable": {"thread_id": f"topic_{hash(topic)}"},
                "recursion_limit": self.max_iter * 2 + 10,  # Safety margin
            }
            try:
                logger.info(f"Executing graph for topic: {topic[:50]}... (recursion_limit={self.max_iter * 2 + 10})")
                final_state = None
                async for state in self.graph.astream(initial_state, config):
                    final_state = state
                if final_state:
                    last_key = list(final_state.keys())[-1]
                    result_state = final_state[last_key]
                    analysis_result = result_state.get("analysis_result")
                    if analysis_result:

                        class GraphResult:

                            def __init__(self, data):
                                self.pydantic = data
                                self.raw = data.get("insights", "")

                        return GraphResult(analysis_result)
                raise RuntimeError("Graph execution completed but no result found")
            except Exception as e:
                logger.error(f"Graph execution failed: {e}", exc_info=True)
                raise

    def stop(self):
        """Clean up resources"""
        try:
            if self.mcp_client:
                pass
        except Exception as e:
            logger.warning(f"Error during cleanup: {e}")


class OpenTelemetryMiddleware(BaseHTTPMiddleware):
    """Middleware to extract and set OpenTelemetry context from HTTP headers."""

    async def dispatch(self, request, call_next):
        # Extract trace context from HTTP headers
        carrier = dict(request.headers)
        extracted_context = extract(carrier)
        
        # Log trace context extraction for debugging
        if 'traceparent' in carrier:
            logger.debug(f"[Trace] Extracted traceparent: {carrier['traceparent'][:50]}...")
        else:
            logger.debug("[Trace] No traceparent header in request")

        # Attach the context for this request
        token = otel_context.attach(extracted_context)
        try:
            response = await call_next(request)
            return response
        except Exception as e:
            # Ensure context is maintained even during exceptions
            logger.error(f"[Trace] Request failed but context maintained: {e}")
            raise
        finally:
            # Always detach context, even in error cases
            otel_context.detach(token)
            logger.debug("[Trace] Context detached")
