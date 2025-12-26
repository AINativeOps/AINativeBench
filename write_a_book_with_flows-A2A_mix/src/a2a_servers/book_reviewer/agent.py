"""Book Reviewer Agent - Layer 3: LangGraph Agent Definition"""

import logging
import os
from typing import Any
from dotenv import load_dotenv
from .review_book_langgraph import ReviewBookGraph

logger = logging.getLogger(__name__)
load_dotenv()


class BookReviewerAgent:
    """Agent that reviews complete books for quality and consistency."""

    SUPPORTED_CONTENT_TYPES = ["text/plain", "application/json"]

    def __init__(self) -> None:
        logger.info("Initializing BookReviewerAgent with LangGraph")
        # Graph will be instantiated per request for clean state
        self.mcp_server_url = os.environ.get(
            "MCP_SERVER_URL", "http://127.0.0.1:8150/sse"
        )

    async def invoke(self, data: dict[str, Any], context_id: str) -> dict:
        """Execute the book review task."""
        topic = data.get("topic", "")
        goal = data.get("goal", "")
        title = data.get("title", "")
        book_outline = data.get("book_outline", [])
        chapter_count = data.get("chapter_count", 0)
        chapters = data.get("chapters", [])
        book_file_path = data.get("book_file_path", "")

        logger.info(f"Reviewing book: {title}")

        # Create new graph instance for clean state
        graph_instance = ReviewBookGraph(mcp_server_url=self.mcp_server_url)

        # Execute the graph
        result = await graph_instance.kickoff_async(
            inputs={
                "topic": topic,
                "goal": goal,
                "title": title,
                "book_outline": book_outline,
                "chapter_count": chapter_count,
                "book_file_path": book_file_path,
                "chapters": chapters,
            }
        )

        # Extract review from result
        review_feedback = result.raw if hasattr(result, "raw") else str(result)
        logger.info(f"Book review completed for: {title}")

        return {"review": review_feedback, "status": "reviewed"}
