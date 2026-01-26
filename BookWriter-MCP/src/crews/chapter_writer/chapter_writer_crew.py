from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task
from crewai_tools import MCPServerAdapter
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv
import os
import sys
from pathlib import Path

# Add parent directories to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from shared.types import Chapter


@CrewBase
class WriteBookChapterCrew:
    """Write Book Chapter Crew - Responsible for researching and writing individual book chapters"""

    agents_config = "config/agents.yaml"
    tasks_config = "config/tasks.yaml"

    def __init__(self):
        """Initialize the WriteBookChapterCrew with LLM configuration"""
        # Load environment variables for API keys and configurations
        load_dotenv()

        project_root = Path(__file__).resolve().parents[3]
        crewai_storage = project_root / ".crewai"
        crewai_storage.mkdir(parents=True, exist_ok=True)
        os.environ["CREWAI_STORAGE_DIR"] = str(crewai_storage)

        # Configure the language model with environment variables
        self.llm = ChatOpenAI(
            openai_api_base=os.environ.get(
                "OPENAI_API_BASE", "https://api.openai.com/v1"
            ),
            openai_api_key=os.environ.get("OPENAI_API_KEY"),
            temperature=os.environ.get("TEMPERATURE", 0.7),
            model_name=os.environ.get("MODEL_NAME", "gpt-4"),
            top_p=os.environ.get("TOP_P", 0.3),
        )

        # Add MCP server configuration with environment variable override
        self.mcp_server_url = os.environ.get(
            "MCP_SERVER_URL", "http://127.0.0.1:8150/sse"
        )

        # Initialize MCP adapter with explicit SSE transport configuration
        self.mcp_adapter = MCPServerAdapter(
            {
                "url": self.mcp_server_url,
                "transport": "sse",
            }
        )

    @agent
    def researcher(self) -> Agent:
        """
        Creates a research agent equipped with web search capabilities.
        This agent specializes in gathering detailed information for specific chapter topics.
        """
        # Filter tools for Chapter Researcher - needs search and keywords
        allowed_tools = [
            "bocha_websearch_tool",
            "extract_keywords",
        ]
        filtered_tools = [
            tool for tool in self.mcp_adapter.tools if tool.name in allowed_tools
        ]

        return Agent(
            config=self.agents_config["researcher"],
            tools=filtered_tools,
            llm=self.llm,
            verbose=True,
            max_iter=self.agents_config["researcher"].get("max_iter", 8),
        )

    @agent
    def writer(self) -> Agent:
        """
        Creates a writer agent that transforms research into well-structured chapters.
        This agent excels at creating engaging, informative content in markdown format.
        """
        # Filter tools for Writer - needs writing quality and formatting tools
        allowed_tools = [
            "count_words",
            "analyze_chapter_quality",
            "validate_markdown_structure",
        ]
        filtered_tools = [
            tool for tool in self.mcp_adapter.tools if tool.name in allowed_tools
        ]

        return Agent(
            config=self.agents_config["writer"],
            tools=filtered_tools,
            llm=self.llm,
            verbose=True,
            max_iter=self.agents_config["writer"].get("max_iter", 8),
        )

    @task
    def research_chapter(self) -> Task:
        """
        Defines the chapter research task that gathers specific information for individual chapters.
        """
        return Task(
            config=self.tasks_config["research_chapter"],
        )

    @task
    def write_chapter(self) -> Task:
        """
        Defines the chapter writing task that creates comprehensive chapter content.
        Uses Pydantic model for structured output.
        """
        return Task(config=self.tasks_config["write_chapter"], output_pydantic=Chapter)

    @crew
    def crew(self) -> Crew:
        """
        Creates the Write Book Chapter Crew with proper task sequencing.
        The crew follows a sequential process: research first, then chapter writing.
        """
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
            memory=True,
            verbose=True,
            max_rpm=None,
        )

    def stop(self) -> None:
        """
        Clean up MCP adapter connections when execution finishes.
        This method should be called after crew execution completes.
        """
        try:
            if hasattr(self, "mcp_adapter") and self.mcp_adapter:
                self.mcp_adapter.stop()
        except Exception:
            # Silently handle cleanup errors to avoid disrupting main execution flow
            pass
