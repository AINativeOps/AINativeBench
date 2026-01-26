from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv
import os
from pathlib import Path
from crewai_tools import MCPServerAdapter


@CrewBase
class ShakespeareGeneratorCrew:
    """Shakespearean X Post Generation Crew"""

    agents_config = "config/agents.yaml"
    tasks_config = "config/tasks.yaml"

    def __init__(self, llm=None):
        load_dotenv()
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
    def shakespearean_bard(self) -> Agent:
        """Shakespearean bard agent"""
        allowed_tools = [
            "keyword_extractor",
            "character_counter_tool",
            "emoji_detector_tool",
            "post_structure_validator",
            "shakespearean_style_detector",
            "tone_analyzer",
        ]
        filtered_tools = [
            tool for tool in self.mcp_adapter.tools if tool.name in allowed_tools
        ]
        return Agent(
            config=self.agents_config["shakespearean_bard"],
            tools=filtered_tools,
            verbose=True,
            memory=True,
            llm=self.default_llm,
        )

    @task
    def write_x_post(self) -> Task:
        return Task(
            config=self.tasks_config["write_x_post"], agent=self.shakespearean_bard()
        )

    @crew
    def crew(self) -> Crew:
        """Creates the Shakespearean X Post Crew"""
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
            memory=True,
            verbose=True,
        )

    def stop(self) -> None:
        """Clean up MCP adapter connections"""
        try:
            if hasattr(self, "mcp_adapter") and self.mcp_adapter:
                self.mcp_adapter.stop()
        except Exception:
            pass
