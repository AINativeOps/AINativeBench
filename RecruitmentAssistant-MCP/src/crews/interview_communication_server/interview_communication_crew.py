import os
from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task
from langchain_openai import ChatOpenAI
from pathlib import Path
from crewai_tools import MCPServerAdapter


@CrewBase
class InterviewCommunicationCrew:
    """Interview Communication Crew - Handles interview prep and communications"""

    agents_config = "config/agents.yaml"
    tasks_config = "config/tasks.yaml"

    def __init__(self, llm=None, results_folder=None):
        """Initialize Interview Communication Crew

        Args:
            llm: Language model to use
            results_folder: Path to results folder for output files
        """
        project_root = Path(__file__).resolve().parents[3]
        crewai_storage = project_root / ".crewai"
        crewai_storage.mkdir(parents=True, exist_ok=True)
        os.environ["CREWAI_STORAGE_DIR"] = str(crewai_storage)

        self.default_llm = llm or ChatOpenAI(
            openai_api_base=os.environ.get(
                "OPENAI_API_BASE", "https://api.openai.com/v1"
            ),
            openai_api_key=os.environ.get("OPENAI_API_KEY"),
            temperature=os.environ.get("TEMPERATURE", 0.7),
            model_name=os.environ.get("MODEL_NAME", "gpt-4"),
            top_p=os.environ.get("TOP_P", 0.3),
        )
        self.results_folder = results_folder
        self.mcp_server_url = os.environ.get(
            "MCP_SERVER_URL", "http://127.0.0.1:8150/sse"
        )
        self.mcp_adapter = MCPServerAdapter(
            {"url": self.mcp_server_url, "transport": "sse"}
        )

    @agent
    def interview_coordinator(self) -> Agent:
        """Comprehensive Interview Coordinator"""
        allowed_tools = [
            "comprehensive_interview_material_generator",
            "email_template_generator",
        ]
        filtered_tools = [
            tool for tool in self.mcp_adapter.tools if tool.name in allowed_tools
        ]
        return Agent(
            config=self.agents_config["interview_coordinator"],
            tools=filtered_tools,
            allow_delegation=False,
            llm=self.default_llm,
        )

    @task
    def prepare_interview_materials_task(self) -> Task:
        """Comprehensive Interview Materials Preparation Task"""
        output_file = None
        if self.results_folder:
            from pathlib import Path

            output_file = str(
                Path(self.results_folder) / "reports" / "3_interview_materials.md"
            )
        return Task(
            config=self.tasks_config["prepare_interview_materials"],
            agent=self.interview_coordinator(),
            output_file=output_file,
        )

    @crew
    def crew(self) -> Crew:
        """Create Interview Communication Crew"""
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
