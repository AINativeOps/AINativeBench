"""Topic Analyzer Agent - A2A Wrapper"""

import logging
import os
from typing import Any

from dotenv import load_dotenv
from .topic_analyzer_langgraph import TopicAnalyzerGraph

logger = logging.getLogger(__name__)
load_dotenv()


class TopicAnalyzerAgent:
    """Agent that analyzes topics and provides insights for X post generation."""

    SUPPORTED_CONTENT_TYPES = ["text/plain", "application/json"]

    def __init__(self):
        logger.info("TopicAnalyzerAgent initialized with LangGraph")
        # Graph will be instantiated per request to ensure clean state
        self.mcp_server_url = os.environ.get(
            "MCP_SERVER_URL", "http://127.0.0.1:8150/sse"
        )

    async def invoke(self, data: dict[str, Any], context_id: str) -> dict:
        """Execute the topic analysis task.

        Args:
            data: Dictionary containing 'topic'
            context_id: Context ID for this invocation

        Returns:
            Dictionary with 'insights', 'keywords', 'complexity'
        """
        topic = data.get("topic", "")

        if not topic:
            raise ValueError("'topic' is required")

        logger.info(f"Analyzing topic: {topic[:50]}...")

        # Create graph instance
        graph_instance = TopicAnalyzerGraph(mcp_server_url=self.mcp_server_url)

        try:
            # Execute graph
            result = await graph_instance.kickoff_async(inputs={"topic": topic})

            # Extract result from graph output
            analysis_result = result.pydantic

            logger.info(f"Topic analysis completed")

            # Return structured result
            return analysis_result

        finally:
            # Cleanup
            if graph_instance:
                graph_instance.stop()
