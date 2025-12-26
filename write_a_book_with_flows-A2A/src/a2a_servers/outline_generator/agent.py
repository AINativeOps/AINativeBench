"""Outline Generator Agent - Layer 3: CrewAI Agent Definition

This module defines the Outline Generator agent that generates book outlines.
"""

import logging
import os
from typing import Any

from dotenv import load_dotenv

from .outline_generator import OutlineGenerator

logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()


class OutlineAgent:
    """Agent that generates book outlines from topics and goals."""
    
    # Define supported content types for A2A protocol
    SUPPORTED_CONTENT_TYPES = ['text/plain', 'application/json']
    
    def __init__(self) -> None:
        """Initialize the Outline Agent with crew."""
        self.crew_instance = None
        logger.info("OutlineAgent initialized")
    
    async def invoke(self, data: dict[str, Any], context_id: str) -> dict:
        """Execute the outline generation task.
        
        Args:
            data: Dictionary containing 'topic' and 'goal'
            context_id: Context ID for this invocation
        
        Returns:
            Dictionary with 'chapters' list containing ChapterOutline objects
        """
        topic = data.get('topic', '')
        goal = data.get('goal', '')
        
        if not topic or not goal:
            raise ValueError("Both 'topic' and 'goal' are required")
        
        logger.info(f"Generating outline for topic: {topic[:50]}...")
        
        # Create generator instance
        self.crew_instance = OutlineGenerator()
        
        try:
            # Execute crew with MCP adapter lifecycle management
            with self.crew_instance.mcp_adapter as tools:
                result = self.crew_instance.crew().kickoff(
                    inputs={"topic": topic, "goal": goal}
                )
            
            # Extract chapters from CrewOutput (has pydantic_output due to output_pydantic=BookOutline)
            # Access via pydantic_output or dictionary notation
            if hasattr(result, 'pydantic') and result.pydantic:
                chapters = result.pydantic.chapters
            elif hasattr(result, 'pydantic_output') and result.pydantic_output:
                chapters = result.pydantic_output.chapters
            else:
                # Fallback to dictionary access
                chapters = result.get("chapters", []) if hasattr(result, 'get') else result["chapters"]
            
            logger.info(f"Generated outline with {len(chapters)} chapters")
            
            # Convert ChapterOutline objects to dictionaries for JSON serialization
            chapters_dict = []
            for ch in chapters:
                if isinstance(ch, dict):
                    # Already a dictionary
                    chapters_dict.append(ch)
                elif hasattr(ch, 'title') and hasattr(ch, 'description'):
                    # Pydantic object, convert to dict
                    chapters_dict.append({
                        "title": ch.title,
                        "description": ch.description
                    })
                elif hasattr(ch, 'model_dump'):
                    # Pydantic v2 object
                    chapters_dict.append(ch.model_dump())
                elif hasattr(ch, 'dict'):
                    # Pydantic v1 object
                    chapters_dict.append(ch.dict())
            
            return {
                "chapters": chapters_dict
            }
            
        finally:
            # Cleanup
            if self.crew_instance:
                self.crew_instance.stop()
                self.crew_instance = None
