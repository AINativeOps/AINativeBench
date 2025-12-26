from typing import List
from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv
import os
from crewai_tools import MCPServerAdapter


@CrewBase
class GameBuilderCrew:
    """GameBuilder crew"""

    agents_config = "config/agents.yaml"
    tasks_config = "config/tasks.yaml"

    def __init__(self, llm=None):
        load_dotenv()
        self.default_llm = (
            ChatOpenAI(
                openai_api_base=os.environ.get(
                    "OPENAI_API_BASE", "https://api.openai.com/v1"
                ),
                openai_api_key=os.environ.get("OPENAI_API_KEY"),
                temperature=os.environ.get("TEMPERATURE", 0.7),
                model_name=os.environ.get("MODEL_NAME", "gpt-4"),
                top_p=os.environ.get("TOP_P", 0.3),
                request_timeout=int(os.environ.get("REQUEST_TIMEOUT", 600)),
            )
            if os.environ.get("OPENAI_API_KEY")
            else None
        )
        model_name_for_print = os.environ.get("MODEL_NAME", "default").split("/")[-1]
        log_file_name = f"{model_name_for_print}.json"
        self.log_file_path = os.path.join(os.getcwd(), "log", log_file_name)
        self.mcp_server_url = os.environ.get(
            "MCP_SERVER_URL", "http://127.0.0.1:8750/sse"
        )
        self.mcp_adapter = MCPServerAdapter(
            {"url": self.mcp_server_url, "transport": "sse"}
        )

    @agent
    def senior_engineer_agent(self) -> Agent:
        return Agent(
            config=self.agents_config["senior_engineer_agent"],
            allow_delegation=False,
            verbose=True,
            memory=False,
            llm=self.default_llm,
        )

    @agent
    def qa_engineer_agent(self) -> Agent:
        return Agent(
            config=self.agents_config["qa_engineer_agent"],
            tools=self.mcp_adapter.tools,
            allow_delegation=False,
            verbose=True,
            memory=False,
            llm=self.default_llm,
        )

    @agent
    def chief_qa_engineer_agent(self) -> Agent:
        return Agent(
            config=self.agents_config["chief_qa_engineer_agent"],
            tools=self.mcp_adapter.tools,
            allow_delegation=False,
            verbose=True,
            memory=False,
            llm=self.default_llm,
        )

    @task
    def code_task(self) -> Task:
        return Task(
            config=self.tasks_config["code_task"], agent=self.senior_engineer_agent()
        )

    @task
    def review_task(self) -> Task:
        return Task(
            config=self.tasks_config["review_task"], agent=self.qa_engineer_agent()
        )

    @task
    def evaluate_task(self) -> Task:
        return Task(
            config=self.tasks_config["evaluate_task"],
            agent=self.chief_qa_engineer_agent(),
        )

    @crew
    def crew(self) -> Crew:
        """Creates the GameBuilderCrew"""
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
            verbose=True,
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
            pass
