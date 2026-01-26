from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task
from crewai_tools import MCPServerAdapter
from langchain_openai import ChatOpenAI
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


@CrewBase
class TemplateSelectionCrew:
    """Template selection crew with enhanced tracing"""

    agents_config = "config/agents.yaml"
    tasks_config = "config/tasks.yaml"

    def __init__(self, llm=None):
        project_root = Path(__file__).resolve().parents[3]
        crewai_storage = project_root / ".crewai"
        crewai_storage.mkdir(parents=True, exist_ok=True)
        os.environ["CREWAI_STORAGE_DIR"] = str(crewai_storage)

        self.default_llm = ChatOpenAI(
            openai_api_base=os.environ.get(
                "OPENAI_API_BASE", "https://api.openai.com/v1"
            ),
            openai_api_key=os.environ.get("OPENAI_API_KEY"),
            temperature=os.environ.get("TEMPERATURE", 0.7),
            model_name=os.environ.get("MODEL_NAME", "gpt-4"),
            top_p=os.environ.get("TOP_P", 0.3),
        )
        self.mcp_server_url = os.environ.get(
            "MCP_SERVER_URL", "http://127.0.0.1:8150/sse"
        )
        self.mcp_adapter = MCPServerAdapter(
            {"url": self.mcp_server_url, "transport": "sse"}
        )

    @agent
    def senior_react_engineer_agent(self) -> Agent:
        # Filter tools for Senior React Engineer - only needs to learn options
        allowed_tools = [
            "learn_landing_page_options",
        ]
        filtered_tools = [
            tool for tool in self.mcp_adapter.tools if tool.name in allowed_tools
        ]

        return Agent(
            config=self.agents_config["senior_react_engineer"],
            allow_delegation=False,
            tools=filtered_tools,
            verbose=True,
            llm=self.default_llm,
            max_iter=self.agents_config["senior_react_engineer"].get(
                "max_iter", 6
            ),  # CrewAI native parameter
        )

    @task
    def choose_template(self) -> Task:
        return Task(
            config=self.tasks_config["choose_template_task"],
            agent=self.senior_react_engineer_agent(),
        )

    @crew
    def crew(self) -> Crew:
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
            memory=True,
            verbose=True,
        )

    def stop(self) -> None:
        """Clean up MCP adapter connections when execution finishes."""
        try:
            if hasattr(self, "mcp_adapter") and self.mcp_adapter:
                self.mcp_adapter.stop()
        except Exception:
            pass
