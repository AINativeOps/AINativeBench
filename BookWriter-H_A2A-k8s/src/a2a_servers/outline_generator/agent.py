"""Outline Generator Agent - Layer 3: AutoGen Agent Definition

This module defines the Outline Generator agent that generates book outlines.
"""

import logging
import os
from typing import Any

from dotenv import load_dotenv

from .outline_generator_autogen import OutlineGeneratorAutogen

logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()


class OutlineAgent:
    """Agent that generates book outlines from topics and goals."""
    
    # Define supported content types for A2A protocol
    SUPPORTED_CONTENT_TYPES = ['text/plain', 'application/json']
    
    def __init__(self) -> None:
        """Initialize the Outline Agent with AutoGen."""
        self.agent_instance = None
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
        
        # Create AutoGen agent instance
        self.agent_instance = OutlineGeneratorAutogen()
        
        try:
            # Execute AutoGen workflow
            outline = await self.agent_instance.kickoff(
                topic=topic,
                goal=goal
            )
            
            logger.info(f"Generated outline with {len(outline.chapters)} chapters")
            
            # Convert ChapterOutline objects to dictionaries for JSON serialization
            chapters_dict = []
            for ch in outline.chapters:
                if isinstance(ch, dict):
                    # Already a dictionary
                    chapters_dict.append(ch)
                elif hasattr(ch, 'model_dump'):
                    # Pydantic v2 object
                    chapters_dict.append(ch.model_dump())
                elif hasattr(ch, 'dict'):
                    # Pydantic v1 object
                    chapters_dict.append(ch.dict())
                else:
                    # Fallback: manual conversion
                    chapters_dict.append({
                        "title": ch.title,
                        "description": ch.description
                    })
            
            return {
                "chapters": chapters_dict
            }
            
        finally:
            # Cleanup
            if self.agent_instance:
                await self.agent_instance.stop()
                self.agent_instance = None
