"""
Compliance Checker LangGraph Implementation

This module implements the compliance checker logic using LangGraph state machine,
replacing the original CrewAI implementation while maintaining identical functionality.
"""

import json
import logging
import os
import re
from pathlib import Path
from typing import Any, Literal, Annotated

import yaml
from dotenv import load_dotenv
from langchain_core.messages import AIMessage, HumanMessage, AnyMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langchain_mcp_adapters.client import MultiServerMCPClient
from typing_extensions import TypedDict

from shared import ComplianceReport

logger = logging.getLogger(__name__)
load_dotenv()


class GraphState(TypedDict):
    """Define the state structure for the compliance checker graph."""
    messages: Annotated[list[AnyMessage], add_messages]
    reviewed_sqlquery: str
    final_report: ComplianceReport | None
    iteration_count: int  # Track loop iterations to prevent infinite loops


class ComplianceCheckerGraph:
    """
    LangGraph implementation of the compliance checker.
    
    This class builds and manages a state graph for SQL compliance checking,
    with explicit nodes for agent reasoning, tool execution, and output formatting.
    """
    
    def __init__(self, llm=None, mcp_server_url=None):
        """
        Initialize the Compliance Checker Graph.
        
        Args:
            llm: Optional custom LLM instance
            mcp_server_url: URL of the MCP server for database tools
        """
        # Load configuration
        self.config = self._load_config()
        
        model_name = os.environ.get("COMPLIANCE_CHECKER_MODEL", "gpt-4o-mini")
        if "/" in model_name:
            model_name = model_name.split("/", 1)[1]

        # Setup LLM (uses litellm for openai/ or deepseek/ prefixes, direct otherwise)
        self.llm = llm if llm else ChatOpenAI(
            model=model_name,
            temperature=0.0,
            openai_api_base=os.environ.get("OPENAI_API_BASE", "https://api.openai.com/v1"),
            openai_api_key=os.environ.get("OPENAI_API_KEY"),
        )
        
        # Setup MCP
        self.mcp_server_url = mcp_server_url or os.environ.get(
            "MCP_SERVER_URL", "http://127.0.0.1:8123/sse"
        )
        self.mcp_client = None
        self.all_mcp_tools = []
        self.mcp_tools = []
        self.llm_with_tools = self.llm
        
        # Build the graph
        self.graph = None
        logger.info("ComplianceCheckerGraph initialized")
    
    def _load_config(self) -> dict:
        """Load configuration from YAML files."""
        config_dir = Path(__file__).parent / "config"
        
        with open(config_dir / "agents.yaml", "r") as f:
            agents_config = yaml.safe_load(f)
        
        with open(config_dir / "tasks.yaml", "r") as f:
            tasks_config = yaml.safe_load(f)
        
        # Extract max_iter for LangGraph recursion_limit
        agent_config = agents_config["compliance_checker_agent"]
        self.max_iter = agent_config.get("max_iter", 8)
        logger.info(f"Compliance checker max_iter set to: {self.max_iter}")
        
        return {
            "agent": agent_config,
            "task": tasks_config["compliance_task"]
        }
    
    async def _load_mcp_tools(self):
        """Load and filter MCP tools for compliance checking."""
        try:
            server_config = {
                "compliance_checker_mcp": {
                    "url": self.mcp_server_url,
                    "transport": "sse",
                }
            }
            
            self.mcp_client = MultiServerMCPClient(server_config)
            self.all_mcp_tools = await self.mcp_client.get_tools()
            
            logger.info(f"Loaded {len(self.all_mcp_tools)} MCP tools")
            
            # Filter tools for compliance checking
            self._filter_tools_for_compliance()
            
            # Bind tools to LLM if available
            if self.mcp_tools:
                self.llm_with_tools = self.llm.bind_tools(self.mcp_tools)
                logger.info(f"Bound {len(self.mcp_tools)} tools to LLM")
            else:
                logger.warning("No MCP tools available for compliance checking")
                
        except Exception as e:
            logger.warning(f"Failed to load MCP tools: {e}")
            self.mcp_tools = []
    
    def _filter_tools_for_compliance(self):
        """Filter tools relevant for compliance checking."""
        allowed_tools = [
            "get_database_schema",
            "check_table_exists",
        ]
        
        self.mcp_tools = [
            tool for tool in self.all_mcp_tools
            if tool.name in allowed_tools
        ]
        
        logger.info(
            f"Filtered to {len(self.mcp_tools)} compliance-relevant tools: "
            f"{[t.name for t in self.mcp_tools]}"
        )
    
    def _create_compliance_prompt(self, reviewed_sqlquery: str) -> str:
        """Create the compliance checking prompt from configuration."""
        agent_config = self.config["agent"]
        task_config = self.config["task"]
        
        # Build prompt from agent backstory and task description
        backstory = agent_config["backstory"]
        role = agent_config["role"]
        goal = agent_config["goal"]
        task_description = task_config["description"]
        
        prompt = f"""You are a {role}.

Your Goal: {goal}

Background: {backstory}

{task_description}

SQL Query to Review:
{reviewed_sqlquery}

Please perform your compliance check and provide your report."""
        
        return prompt
    
    def _agent_node(self, state: GraphState) -> dict:
        """
        Agent node: Invoke LLM to analyze SQL query for compliance.
        
        This node either:
        1. Starts the compliance check with the initial prompt
        2. Continues reasoning after tool execution
        """
        # Increment iteration count
        current_iteration = state.get("iteration_count", 0) + 1
        
        # First call: create initial prompt
        if not state.get("messages"):
            reviewed_sqlquery = state["reviewed_sqlquery"]
            prompt = self._create_compliance_prompt(reviewed_sqlquery)
            messages = [HumanMessage(content=prompt)]
            logger.info("Created initial compliance prompt")
        else:
            # Subsequent calls: use existing message history
            messages = state["messages"]
            logger.info(
                f"Processing with {len(messages)} messages (iteration {current_iteration})"
            )
        
        # Invoke LLM (with tools bound)
        response = self.llm_with_tools.invoke(messages)
        
        logger.info(f"Agent node: Generated response with {len(response.content)} chars")
        
        return {"messages": [response], "iteration_count": current_iteration}
    
    def _should_continue(self, state: GraphState) -> Literal["tools", "format_output"]:
        """
        Conditional edge: Decide whether to execute tools or format output.
        
        Returns:
            "tools" if the AI wants to call tools
            "format_output" if the AI is done reasoning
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
            logger.info(f"Routing to tools: {len(last_message.tool_calls)} tool calls")
            return "tools"
        
        logger.info("Routing to format_output: No tool calls")
        return "format_output"
    
    def _format_output_node(self, state: GraphState) -> dict:
        """
        Format output node: Extract and structure the compliance report.
        
        This node:
        1. Tries to extract the report from the AI's response
        2. Falls back to structured output if extraction fails
        """
        messages = state.get("messages", [])
        reviewed_sqlquery = state["reviewed_sqlquery"]
        
        # Get the last AI message
        ai_messages = [m for m in messages if isinstance(m, AIMessage)]
        if not ai_messages:
            logger.error("No AI messages found in state")
            return {"final_report": ComplianceReport(report="ERROR: No response generated")}
        
        last_message = ai_messages[-1]
        content = last_message.content
        
        # Try to extract report from response
        try:
            report_result = self._extract_report_from_response(content, reviewed_sqlquery)
            logger.info("Successfully extracted compliance report from response")
        except Exception as e:
            logger.warning(f"Failed to extract report, using structured output: {e}")
            # Fallback: request structured output
            report_result = self._get_structured_output(messages, reviewed_sqlquery)
        
        return {"final_report": report_result}
    
    def _extract_report_from_response(
        self, content: str, reviewed_sqlquery: str
    ) -> ComplianceReport:
        """
        Attempt to extract compliance report from AI response text.
        
        Args:
            content: The AI's response text
            reviewed_sqlquery: The SQL query being checked
            
        Returns:
            ComplianceReport object
            
        Raises:
            ValueError: If report cannot be extracted
        """
        # The response should contain the compliance report
        # Look for VERDICT: PASS or VERDICT: FAIL
        if not content or not content.strip():
            raise ValueError("Empty response content")
        
        # Check if response contains a verdict
        if "VERDICT:" not in content.upper():
            raise ValueError("No verdict found in response")
        
        # The entire content is the report
        report = content.strip()
        
        logger.info(f"Extracted report with verdict: {report[:100]}...")
        return ComplianceReport(report=report)
    
    def _get_structured_output(
        self, messages: list, reviewed_sqlquery: str
    ) -> ComplianceReport:
        """
        Request structured output from LLM when direct extraction fails.
        
        Args:
            messages: Conversation history
            reviewed_sqlquery: The SQL query being checked
            
        Returns:
            ComplianceReport object
        """
        # Use a fresh LLM instance without any tool bindings to avoid
        # the LLM calling tools instead of populating the structured output schema.
        from langchain_openai import ChatOpenAI
        clean_llm = ChatOpenAI(
            model=self.llm.model_name,
            temperature=0.0,
            openai_api_base=self.llm.openai_api_base,
            openai_api_key=self.llm.openai_api_key,
        )
        structured_llm = clean_llm.with_structured_output(ComplianceReport)

        # Extract reasoning text from conversation, skipping tool-call messages
        reasoning_text = ""
        for m in messages:
            if isinstance(m, AIMessage) and m.content and not getattr(m, 'tool_calls', None):
                reasoning_text = m.content[-3000:]

        prompt = (
            f"Compliance check results:\n{reasoning_text}\n\n"
            f"SQL: {reviewed_sqlquery[:500]}\n\n"
            "Provide a structured compliance report with a clear VERDICT (PASS or FAIL)."
        )
        result = structured_llm.invoke(prompt)
        
        logger.info("Generated structured compliance report")
        return result
    
    def _build_graph(self) -> StateGraph:
        """
        Build the LangGraph state machine.
        
        Graph structure:
        START → compliance_reasoning → [conditional] → compliance_tools → compliance_reasoning (loop)
                                                    → compliance_format_output → END
        """
        graph_builder = StateGraph(GraphState)
        
        # Add nodes
        graph_builder.add_node("compliance_reasoning", self._agent_node)
        
        # Add tool node only if tools are available
        if self.mcp_tools:
            graph_builder.add_node("compliance_tools", ToolNode(self.mcp_tools))
        
        graph_builder.add_node("compliance_format_output", self._format_output_node)
        
        # Add edges
        graph_builder.add_edge(START, "compliance_reasoning")
        
        # Conditional routing from agent
        if self.mcp_tools:
            graph_builder.add_conditional_edges(
                "compliance_reasoning",
                self._should_continue,
                {
                    "tools": "compliance_tools",
                    "format_output": "compliance_format_output"
                }
            )
            # Tools loop back to agent
            graph_builder.add_edge("compliance_tools", "compliance_reasoning")
        else:
            # No tools: go directly to format_output
            graph_builder.add_edge(
                "compliance_reasoning", "compliance_format_output"
            )
        
        graph_builder.add_edge("compliance_format_output", END)
        
        # Compile graph with memory
        checkpointer = InMemorySaver()
        return graph_builder.compile(checkpointer=checkpointer)
    
    async def kickoff_async(self, inputs: dict) -> Any:
        """
        Execute the compliance check asynchronously.
        
        Args:
            inputs: Dictionary containing 'reviewed_sqlquery'
            
        Returns:
            Object with 'pydantic' attribute containing ComplianceReport
        """
        reviewed_sqlquery = inputs.get("reviewed_sqlquery", "")
        
        if not reviewed_sqlquery:
            logger.error("No SQL query provided for compliance check")
            return type('Result', (), {
                'pydantic': ComplianceReport(report="ERROR: No SQL query provided")
            })()
        
        # Load MCP tools if not already loaded
        if not self.mcp_tools and self.mcp_client is None:
            await self._load_mcp_tools()
        
        # Build graph if not already built
        if self.graph is None:
            self.graph = self._build_graph()
            logger.info("Graph built successfully")
        
        # Create initial state
        initial_state = {
            "messages": [],
            "reviewed_sqlquery": reviewed_sqlquery,
            "final_report": None,
            "iteration_count": 0,
        }
        
        # Execute graph
        logger.info(f"Executing compliance check for SQL: {reviewed_sqlquery[:50]}...")
        
        try:
            # Note: recursion_limit is kept as a safety net (2x max_iter)
            # Primary control is via iteration_count in _should_continue
            config = {
                "configurable": {"thread_id": f"compliance_{hash(reviewed_sqlquery)}"},
                "recursion_limit": self.max_iter * 2 + 10,  # Safety margin
            }
            logger.info(f"Executing graph with recursion_limit={self.max_iter * 2 + 10}")
            final_state = await self.graph.ainvoke(initial_state, config)
            
            # Extract result
            final_report = final_state.get("final_report")
            
            if not final_report:
                logger.error("No final report generated")
                final_report = ComplianceReport(report="ERROR: Failed to generate compliance report")
            
            logger.info("Compliance check completed successfully")
            
            # Return result in CrewAI-compatible format
            return type('Result', (), {'pydantic': final_report})()
            
        except Exception as e:
            logger.error(f"Error during graph execution: {e}", exc_info=True)
            return type('Result', (), {
                'pydantic': ComplianceReport(report=f"ERROR: {str(e)}")
            })()
    
    def stop(self):
        """Clean up resources."""
        if self.mcp_client:
            try:
                # MCP client cleanup if needed
                pass
            except Exception as e:
                logger.warning(f"Error during cleanup: {e}")
        logger.info("ComplianceCheckerGraph stopped")
