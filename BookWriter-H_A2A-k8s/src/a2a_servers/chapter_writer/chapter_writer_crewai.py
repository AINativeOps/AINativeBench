import os
from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task
from langchain_openai import ChatOpenAI
from pathlib import Path
from crewai_tools import MCPServerAdapter
from dotenv import load_dotenv

@CrewBase
class WriteBookChapterCrew:
    agents_config = "config/agents.yaml"
    tasks_config = "config/tasks.yaml"

    def __init__(self, llm=None):
        load_dotenv(override=True)
        project_root = Path(__file__).resolve().parents[3]
        crewai_storage = project_root / ".crewai"
        crewai_storage.mkdir(parents=True, exist_ok=True)
        os.environ["CREWAI_STORAGE_DIR"] = str(crewai_storage)
        self.override_llm = llm
        self.mcp_server_url = os.environ.get("MCP_SERVER_URL", "http://127.0.0.1:8150/sse")
        self.mcp_adapter = MCPServerAdapter({"url": self.mcp_server_url, "transport": "sse"})

    def _create_agent_llm(self, env_var: str, default_model: str = "gpt-4o-mini"):
        if self.override_llm is not None:
            return self.override_llm
        return ChatOpenAI(
            openai_api_base=os.environ.get("OPENAI_API_BASE", "https://api.openai.com/v1"),
            openai_api_key=os.environ.get("OPENAI_API_KEY"),
            temperature=float(os.environ.get("TEMPERATURE", 0.7)),
            model_name=os.environ.get(env_var, default_model),
            top_p=float(os.environ.get("TOP_P", 0.3)),
            max_retries=3,
        )

    @agent
    def researcher(self) -> Agent:
        return Agent(
            config=self.agents_config["researcher"],
            tools=self.mcp_adapter.tools,
            memory=False,
            verbose=True,
            llm=self._create_agent_llm("CHAPTER_WRITER_MODEL"),
        )

    @agent
    def writer(self) -> Agent:
        return Agent(
            config=self.agents_config["writer"],
            memory=False,
            verbose=True,
            llm=self._create_agent_llm("CHAPTER_WRITER_MODEL"),
        )

    @task
    def research_chapter(self) -> Task:
        return Task(
            config=self.tasks_config["research_chapter"],
        )

    @task
    def write_chapter(self) -> Task:
        return Task(
            config=self.tasks_config["write_chapter"],
        )

    @crew
    def crew(self) -> Crew:
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
            memory=False,
            verbose=True,
        )

    def stop(self) -> None:
        try:
            if hasattr(self, "mcp_adapter") and self.mcp_adapter:
                self.mcp_adapter.stop()
        except Exception:
            pass
