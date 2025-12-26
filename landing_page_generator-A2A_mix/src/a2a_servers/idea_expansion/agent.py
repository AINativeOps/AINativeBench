"""Layer 3: Business Logic - Idea Expansion Agent Wrapper"""

import logging
import os
from .idea_expansion_langgraph import IdeaExpansionGraph

logger = logging.getLogger(__name__)


class IdeaExpansionAgent:
    """Wrapper for IdeaExpansionGraph - pure business logic without A2A dependencies"""

    def __init__(self):
        logger.info("Initializing IdeaExpansionAgent with LangGraph")
        # MCP server URL configuration
        self.mcp_server_url = os.environ.get(
            "MCP_SERVER_URL", "http://127.0.0.1:8150/sse"
        )

    async def invoke(self, idea: str, session_id: str = None) -> str:
        """
        Execute idea expansion graph

        Args:
            idea: User's idea to expand
            session_id: Optional session identifier

        Returns:
            Expanded idea as string
        """
        # Create new graph instance for clean state
        graph_instance = IdeaExpansionGraph(mcp_server_url=self.mcp_server_url)

        try:
            inputs = {"idea": idea}

            # Execute graph
            result = await graph_instance.kickoff_async(inputs=inputs)

            # Extract result (LangGraph returns a result object)
            return str(result.pydantic)

        finally:
            graph_instance.stop()
