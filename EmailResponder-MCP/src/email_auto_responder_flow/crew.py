# src/email_auto_responder_flow/crew.py
"""
Fixed version: Ensure correct passing of email IDs and details between tasks.
"""

from crewai import Agent, Crew, Process, Task
from crewai.project import CrewBase, agent, crew, task
from crewai.agents.agent_builder.base_agent import BaseAgent
from typing import List
from pydantic import BaseModel, Field
from langchain_openai import ChatOpenAI
from crewai_tools import MCPServerAdapter
from dotenv import load_dotenv
import os
from pathlib import Path

load_dotenv()


class EmailDetail(BaseModel):
    """Detailed information of a single email"""

    email_id: str = Field(..., description="Email ID")
    thread_id: str = Field(..., description="Email thread ID")
    sender: str = Field(..., description="Sender")
    subject: str = Field(..., description="Email subject")
    snippet: str = Field(..., description="Email preview")
    priority: str = Field(..., description="Priority (high/medium/low)")
    response_needed: bool = Field(..., description="Whether response is needed")
    email_type: str = Field(..., description="Email type")


class EmailAnalysis(BaseModel):
    """Enhanced email analysis model - contains detailed email information"""

    total_emails: int = Field(..., description="Total number of emails")
    high_priority: int = Field(..., description="Number of high priority emails")
    medium_priority: int = Field(..., description="Number of medium priority emails")
    low_priority: int = Field(..., description="Number of low priority emails")
    auto_response_candidates: int = Field(
        ..., description="Number of emails suitable for auto-response"
    )
    analysis_summary: str = Field(..., description="Analysis summary")
    email_details: List[EmailDetail] = Field(
        ..., description="Detailed analysis of each email"
    )


class EmailResponse(BaseModel):
    """Email response model"""

    email_id: str = Field(..., description="Original email ID")
    thread_id: str = Field(..., description="Original email thread ID")
    recipient: str = Field(..., description="Recipient email address")
    subject: str = Field(..., description="Reply subject")
    body: str = Field(..., description="Reply content")
    response_type: str = Field(..., description="Response type")


@CrewBase
class EmailAutoResponderFlow:
    """Fixed version Email Auto Responder Flow."""

    agents: List[BaseAgent]
    tasks: List[Task]

    def __init__(self):
        # Reload .env to get latest MCP_SERVER_URL (in case mcp_server updated it)
        load_dotenv(override=True)

        project_root = Path(__file__).resolve().parents[2]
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

        # Initialize MCP adapter with environment variable override
        self.mcp_server_url = os.environ.get(
            "MCP_SERVER_URL", "http://127.0.0.1:8750/sse"
        )

        # Initialize MCP adapter with explicit SSE transport configuration
        self.mcp_adapter = MCPServerAdapter(
            {
                "url": self.mcp_server_url,
                "transport": "sse",
            }
        )

        print(f"🤖 Email Auto Responder initialized with LLM: gpt-4o-mini")
        print(f"🔗 MCP Server URL: {self.mcp_server_url}")

    @agent
    def email_filter_agent(self) -> Agent:
        print("🔍 Initializing Email Filter Agent...")
        return Agent(
            config=self.agents_config["email_filter_agent"],
            tools=self.mcp_adapter.tools,
            verbose=True,
            memory=True,
            llm=self.default_llm,
        )

    @agent
    def email_responder_agent(self) -> Agent:
        print("✍️ Initializing Email Responder Agent...")
        return Agent(
            config=self.agents_config["email_responder_agent"],
            tools=self.mcp_adapter.tools,
            verbose=True,
            memory=True,
            llm=self.default_llm,
        )

    @task
    def fetch_emails_task(self) -> Task:
        print("📥 Setting up Fetch Emails Task...")
        return Task(
            config=self.tasks_config["fetch_emails_task"],
            agent=self.email_filter_agent(),
        )

    @task
    def filter_emails_task(self) -> Task:
        print("🎯 Setting up Filter Emails Task...")
        return Task(
            config=self.tasks_config["filter_emails_task"],
            agent=self.email_filter_agent(),
            context=[self.fetch_emails_task()],
            output_json=EmailAnalysis,  # Use enhanced model
        )

    @task
    def generate_responses_task(self) -> Task:
        print("💬 Setting up Generate Responses Task...")
        return Task(
            config=self.tasks_config["generate_responses_task"],
            agent=self.email_responder_agent(),
            context=[self.filter_emails_task()],
            output_json=EmailResponse,  # Use enhanced model
        )

    @crew
    def crew(self) -> Crew:
        print("🎭 Creating Email Auto Responder Crew...")
        return Crew(
            agents=self.agents,
            tasks=self.tasks,
            process=Process.sequential,
            memory=True,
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
                print("🛑 MCP adapter connections closed")
        except Exception as e:
            # Silently handle cleanup errors to avoid disrupting main execution flow
            print(f"⚠️ MCP adapter cleanup warning: {e}")
