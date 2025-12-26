"""Book Reviewer Agent - Layer 3: CrewAI Agent Definition"""

import logging
import os
from typing import Any
from dotenv import load_dotenv
from .review_book_crew import ReviewBookCrew

logger = logging.getLogger(__name__)
load_dotenv()


class BookReviewerAgent:
    """Agent that reviews complete books for quality and consistency."""
    
    SUPPORTED_CONTENT_TYPES = ['text/plain', 'application/json']
    
    def __init__(self) -> None:
        self.crew_instance = None
        logger.info("BookReviewerAgent initialized")
    
    async def invoke(self, data: dict[str, Any], context_id: str) -> dict:
        """Execute the book review task."""
        topic = data.get('topic', '')
        goal = data.get('goal', '')
        title = data.get('title', '')
        book_outline = data.get('book_outline', [])
        chapter_count = data.get('chapter_count', 0)
        chapters = data.get('chapters', [])
        book_file_path = data.get('book_file_path', '')
        
        # Format chapters for prompt
        chapters_text = ""
        if chapters:
            # Handle both string (complete book content) and list of chapter dicts
            if isinstance(chapters, str):
                chapters_text = chapters
            else:
                chapters_text = "\n\n".join([
                    f"## Chapter: {ch['title']}\n\n{ch['content']}"
                    for ch in chapters
                ])
        
        logger.info(f"Reviewing book: {title}")
        
        self.crew_instance = ReviewBookCrew()
        
        try:
            with self.crew_instance.mcp_adapter as tools:
                result = self.crew_instance.crew().kickoff(
                    inputs={
                        "topic": topic,
                        "goal": goal,
                        "title": title,
                        "book_outline": book_outline,
                        "chapter_count": chapter_count,
                        "book_file_path": book_file_path,
                        "chapters": chapters_text,
                    }
                )
            
            review_feedback = result.raw if hasattr(result, 'raw') else str(result)
            logger.info(f"Book review completed for: {title}")
            
            return {
                "review": review_feedback,
                "status": "reviewed"
            }
            
        finally:
            if self.crew_instance:
                self.crew_instance.stop()
                self.crew_instance = None
