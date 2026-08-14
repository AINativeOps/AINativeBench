import os
from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task
from crewai_tools import MCPServerAdapter
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

@CrewBase
class EmailAutoResponderFlow:
    agents_config = "config/agents.yaml"
    tasks_config = "config/tasks.yaml"

    def __init__(self):
        load_dotenv(override=True)
        self.mcp_server_url = os.environ.get("MCP_SERVER_URL", "http://127.0.0.1:8750/sse")
        self.mcp_adapter = MCPServerAdapter({"url": self.mcp_server_url, "transport": "sse"})
        self.default_llm = ChatOpenAI(
            openai_api_base=os.environ.get("OPENAI_API_BASE", "https://api.openai.com/v1"),
            openai_api_key=os.environ.get("OPENAI_API_KEY"),
            temperature=float(os.environ.get("TEMPERATURE", 0.7)),
            model_name=os.environ.get("MODEL_NAME", "gpt-4"),
            top_p=float(os.environ.get("TOP_P", 0.3)),
        )

    @agent
    def email_filter_agent(self) -> Agent:
        return Agent(
            config=self.agents_config["email_filter_agent"],
            tools=self.mcp_adapter.tools,
            memory=False,
            verbose=True,
            llm=self.default_llm,
        )

    @agent
    def email_analyzer_agent(self) -> Agent:
        return Agent(
            config=self.agents_config["email_analyzer_agent"],
            memory=False,
            verbose=True,
            llm=self.default_llm,
        )

    @agent
    def email_responder_agent(self) -> Agent:
        return Agent(
            config=self.agents_config["email_responder_agent"],
            tools=self.mcp_adapter.tools,
            memory=False,
            verbose=True,
            llm=self.default_llm,
        )

    @task
    def fetch_emails_task(self) -> Task:
        return Task(config=self.tasks_config["fetch_emails_task"], agent=self.email_filter_agent())

    @task
    def filter_emails_task(self) -> Task:
        return Task(config=self.tasks_config["filter_emails_task"], agent=self.email_analyzer_agent())

    @task
    def generate_responses_task(self) -> Task:
        return Task(config=self.tasks_config["generate_responses_task"], agent=self.email_responder_agent())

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
