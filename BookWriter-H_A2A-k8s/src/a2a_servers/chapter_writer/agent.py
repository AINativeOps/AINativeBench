"""Chapter Writer Agent - Layer 3: CrewAI Agent Definition

This module defines the Chapter Writer agent that writes individual book chapters.
"""

import logging
import os
from typing import Any

from dotenv import load_dotenv

from .chapter_writer_crewai import WriteBookChapterCrew

logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()


class ChapterWriterAgent:
    """Agent that writes individual book chapters based on outlines."""
    
    # Define supported content types for A2A protocol
    SUPPORTED_CONTENT_TYPES = ['text/plain', 'application/json']
    
    def __init__(self) -> None:
        """Initialize the Chapter Writer Agent with crew."""
        self.crew_instance = None
        logger.info("ChapterWriterAgent initialized")
    
    async def invoke(self, data: dict[str, Any], context_id: str) -> dict:
        """Execute the chapter writing task.
        
        Args:
            data: Dictionary containing chapter outline and context
            context_id: Context ID for this invocation
        
        Returns:
            Dictionary with 'title' and 'content' for the written chapter
        """
        chapter_title = data.get('chapter_title', '')
        chapter_description = data.get('chapter_description', '')
        topic = data.get('topic', '')
        goal = data.get('goal', '')
        book_outline = data.get('book_outline', [])
        
        if not chapter_title or not chapter_description:
            raise ValueError("Both 'chapter_title' and 'chapter_description' are required")
        
        logger.info(f"Writing chapter: {chapter_title}")
        
        # Create crew instance
        self.crew_instance = WriteBookChapterCrew()
        
        try:
            # Execute crew with MCP adapter lifecycle management (using async kickoff)
            with self.crew_instance.mcp_adapter as tools:
                result = await self.crew_instance.crew().kickoff_async(
                    inputs={
                        "chapter_title": chapter_title,
                        "chapter_description": chapter_description,
                        "topic": topic,
                        "goal": goal,
                        "book_outline": book_outline,
                    }
                )
            
            # Extract chapter data from CrewOutput (has pydantic_output due to output_pydantic=Chapter)
            import re as _re
            if hasattr(result, 'pydantic') and result.pydantic:
                title = result.pydantic.title
                content = result.pydantic.content
            elif hasattr(result, 'pydantic_output') and result.pydantic_output:
                title = result.pydantic_output.title
                content = result.pydantic_output.content
            else:
                # Try to get title from CrewOutput
                try:
                    title = result.get("title", chapter_title)
                    content = result.get("content", "")
                except (KeyError, AttributeError, TypeError):
                    # Fallback: use raw output and extract title from first # header
                    raw = getattr(result, 'raw', '') or getattr(result, 'json_dict', None) or ''
                    if isinstance(raw, dict):
                        title = raw.get("title", chapter_title)
                        content = raw.get("content", "")
                    elif isinstance(raw, str):
                        title_match = _re.search(r'^#\s+(.+)$', raw, _re.MULTILINE)
                        title = title_match.group(1).strip() if title_match else chapter_title
                        content = raw
                    else:
                        title = chapter_title
                        content = str(result) if result else ""
            
            logger.info(f"Chapter written: {title} ({len(content)} characters)")
            
            # Return in expected format
            return {
                "title": title,
                "content": content
            }
            
        finally:
            # Cleanup
            if self.crew_instance:
                self.crew_instance.stop()
                self.crew_instance = None
