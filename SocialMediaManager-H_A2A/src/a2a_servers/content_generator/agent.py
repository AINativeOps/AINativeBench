"""Content Generator Agent - A2A Wrapper for Shakespeare X Post Generation"""

import logging
from typing import Any

from dotenv import load_dotenv
from .shakespeare_generator_crew import ShakespeareGeneratorCrew

logger = logging.getLogger(__name__)
load_dotenv()


class ContentGeneratorAgent:
    """Agent that generates Shakespeare-style X posts."""
    
    SUPPORTED_CONTENT_TYPES = ['text/plain', 'application/json']
    
    def __init__(self):
        self.crew_instance = None
        logger.info("ContentGeneratorAgent initialized")
    
    async def invoke(self, data: dict[str, Any], context_id: str) -> dict:
        """Execute the content generation task.
        
        Args:
            data: Dictionary containing 'topic', 'topic_insights', and optionally 'feedback'
            context_id: Context ID for this invocation
        
        Returns:
            Dictionary with 'x_post' and 'character_count'
        """
        topic = data.get('topic', '')
        topic_insights = data.get('topic_insights', '')
        feedback = data.get('feedback', 'No previous feedback')
        
        if not topic:
            raise ValueError("'topic' is required")
        
        logger.info(f"Generating Shakespeare-style X post for: {topic[:50]}...")
        
        # Create crew instance
        self.crew_instance = ShakespeareGeneratorCrew()
        
        try:
            # Execute crew with MCP adapter lifecycle management
            with self.crew_instance.mcp_adapter as tools:
                result = self.crew_instance.crew().kickoff(
                    inputs={
                        "topic": topic,
                        "topic_insights": topic_insights,
                        "feedback": feedback
                    }
                )
            
            # Extract X post from CrewOutput
            x_post = result.raw if hasattr(result, 'raw') else str(result)
            
            logger.info(f"X post generated: {len(x_post)} characters")
            
            # Return structured result
            return {
                "x_post": x_post,
                "character_count": len(x_post)
            }
            
        finally:
            # Cleanup
            if self.crew_instance:
                self.crew_instance.stop()
                self.crew_instance = None

