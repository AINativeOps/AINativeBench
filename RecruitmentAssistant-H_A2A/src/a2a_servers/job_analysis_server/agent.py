"""Job Analysis Agent - Layer 3: Business Logic Wrapper

This module wraps the JobAnalysisGraph (LangGraph) for use within the A2A architecture.
It is pure business logic with no A2A dependencies.

Migrated from CrewAI to LangGraph while maintaining the same interface.
"""

import logging
import os
from typing import Any, Dict
from .job_analysis_langgraph import JobAnalysisGraph

logger = logging.getLogger(__name__)


class JobAnalysisAgent:
    """Agent wrapper for Job Analysis Graph (LangGraph implementation)"""

    def __init__(self):
        """Initialize the Job Analysis Agent"""
        logger.info("Initializing JobAnalysisAgent with LangGraph")
        self.mcp_server_url = os.environ.get("MCP_SERVER_URL", "http://127.0.0.1:/sse")
        self.graph_instance = None

    async def invoke(self, inputs: Dict[str, Any]) -> str:
        """Execute job analysis

        Args:
            inputs: Dictionary containing:
                - job_title: str
                - company_name: str
                - industry: str
                - description: str
                - technical_requirements: list
                - experience_requirements: list
                - key_skills: str
                - experience_level: str

        Returns:
            str: Job analysis result
        """
        # Create graph instance
        self.graph_instance = JobAnalysisGraph(mcp_server_url=self.mcp_server_url)

        try:
            # Execute graph
            result = await self.graph_instance.kickoff_async(inputs=inputs)

            # Extract result text
            if hasattr(result, "raw_output"):
                return str(result.raw_output)
            elif hasattr(result, "result"):
                return str(result.result)
            else:
                return str(result)
        finally:
            # Clean up
            if self.graph_instance:
                self.graph_instance.stop()
                self.graph_instance = None
