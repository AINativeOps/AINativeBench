import os

from crewai import Agent, Crew, Process, Task, LLM
from crewai.project import CrewBase, agent, crew, task
from markdown_validator.tools.markdownTools import markdown_validation_tool
from dotenv import load_dotenv
from crewai_tools import MCPServerAdapter
from langchain_openai import ChatOpenAI


@CrewBase
class MarkDownValidatorCrew:
    """MarkDownValidatorCrew crew"""

    agents_config = "config/agents.yaml"
    tasks_config = "config/tasks.yaml"

    def __init__(self, llm=None):
        self.default_llm = ChatOpenAI(
            openai_api_base=os.environ.get(
                "OPENAI_API_BASE", "https://api.openai.com/v1"
            ),
            openai_api_key=os.environ.get("OPENAI_API_KEY"),
            temperature=os.environ.get("TEMPERATURE", 0.7),
            model_name=os.environ.get("MODEL_NAME", "gpt-4"),
            top_p=os.environ.get("TOP_P", 0.3),
        )

    @agent
    def RequirementsManager(self) -> Agent:
        return Agent(
            config=self.agents_config["Requirements_Manager"],
            tools=[markdown_validation_tool],
            allow_delegation=False,
            llm=self.default_llm,
            verbose=True,
            step_callback=lambda step: print(f"Step {step} completed"),
        )

    @task
    def syntax_review_task(self) -> Task:
        return Task(
            config=self.tasks_config["syntax_review_task"],
            agent=self.RequirementsManager(),
            verbose=True,
        )

    @crew
    def crew(self) -> Crew:
        """Creates the MarkDownValidatorCrew crew"""
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
            verbose=True,
        )
