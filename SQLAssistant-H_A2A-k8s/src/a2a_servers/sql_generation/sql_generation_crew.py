from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task
from crewai_tools import MCPServerAdapter
from dotenv import load_dotenv
import os
from langchain_openai import ChatOpenAI

from shared import SQLQuery, ReviewedSQLQuery


@CrewBase
class SQLGenerationCrew:
    """
    SQL Generation crew for creating and validating SQL queries.
    
    This crew combines SQL generation and review in a single workflow,
    with two specialized agents working sequentially to produce validated SQL.
    """

    agents_config = "config/agents.yaml"
    tasks_config = "config/tasks.yaml"

    def __init__(self, llm=None, mcp_adapter=None):
        """
        Initialize the SQL Generation Crew.

        Args:
            llm: Optional custom LLM instance.
            mcp_adapter: Optional MCP adapter for database tools.
        """
        load_dotenv(override=True)
        self.override_llm = llm
        self.mcp_adapter = self._create_mcp_adapter(mcp_adapter)

    def _create_agent_llm(self, env_var: str, default_model: str = "gpt-4o-mini"):
        """Create a ChatOpenAI instance for one specific agent."""
        if self.override_llm is not None:
            return self.override_llm

        model_name = os.environ.get(env_var, default_model)
        if "/" in model_name:
            model_name = model_name.split("/", 1)[1]

        return ChatOpenAI(
            openai_api_base=os.environ.get("OPENAI_API_BASE", "https://api.openai.com/v1"),
            openai_api_key=os.environ.get("OPENAI_API_KEY"),
            temperature=float(os.environ.get("TEMPERATURE", 0.7)),
            model_name=model_name,
            top_p=float(os.environ.get("TOP_P", 0.3)),
            max_retries=3,
        )

    def _create_mcp_adapter(self, custom_adapter=None):
        """Create the MCP adapter used by the SQL generation crew."""
        if custom_adapter is not None:
            return custom_adapter

        mcp_server_url = os.environ.get("MCP_SERVER_URL", "http://127.0.0.1:8150/sse")
        return MCPServerAdapter({"url": mcp_server_url, "transport": "sse"})

    @agent
    def sql_generator_agent(self) -> Agent:
        """
        Agent responsible for converting natural language requests into SQL queries.
        Filtered tools: schema exploration and data sampling only.
        """
        # Filter tools for SQL Generator - needs schema exploration
        allowed_tools = [
            "get_database_schema",
            "get_table_sample",
            "get_column_stats",
            "list_tables",
        ]
        filtered_tools = [
            tool for tool in self.mcp_adapter.tools if tool.name in allowed_tools
        ]
        
        return Agent(
            config=self.agents_config["sql_generator_agent"],
            tools=filtered_tools,
            verbose=False,
            memory=False,
            llm=self._create_agent_llm("SQL_GENERATOR_MODEL"),
        )

    @agent
    def sql_reviewer_agent(self) -> Agent:
        """
        Agent responsible for reviewing and optimizing generated SQL queries.
        Filtered tools: syntax validation and schema verification only.
        """
        # Filter tools for SQL Reviewer - needs validation and schema
        allowed_tools = [
            "validate_sql_syntax",
            "get_database_schema",
            "check_table_exists",
        ]
        filtered_tools = [
            tool for tool in self.mcp_adapter.tools if tool.name in allowed_tools
        ]
        
        return Agent(
            config=self.agents_config["sql_reviewer_agent"],
            tools=filtered_tools,
            verbose=False,
            memory=False,
            llm=self._create_agent_llm("SQL_REVIEWER_MODEL"),
        )

    @task
    def generate_sql_task(self) -> Task:
        """
        Task for generating SQL queries from natural language input.
        """
        return Task(
            config=self.tasks_config["generate_sql_task"],
            agent=self.sql_generator_agent(),
            output_pydantic=SQLQuery,
        )

    @task
    def review_sql_task(self) -> Task:
        """
        Task for reviewing and optimizing generated SQL queries.
        """
        return Task(
            config=self.tasks_config["review_sql_task"],
            agent=self.sql_reviewer_agent(),
            context=[self.generate_sql_task()],
            output_pydantic=ReviewedSQLQuery,
        )

    @crew
    def crew(self) -> Crew:
        """
        Creates the SQL Generation crew with both generator and reviewer agents.

        Returns:
            Crew: Configured crew ready for SQL generation and review
        """
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
            verbose=False,
        )

    def stop(self) -> None:
        """
        Clean up MCP adapter connections when execution finishes.
        """
        try:
            if hasattr(self, "mcp_adapter") and self.mcp_adapter:
                self.mcp_adapter.stop()
        except Exception:
            pass
