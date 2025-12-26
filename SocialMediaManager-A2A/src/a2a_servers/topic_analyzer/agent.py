"""Topic Analyzer Agent - A2A Wrapper"""

import logging
from typing import Any

from dotenv import load_dotenv
from .topic_analyzer_crew import TopicAnalyzerCrew

logger = logging.getLogger(__name__)
load_dotenv()


class TopicAnalyzerAgent:
    """Agent that analyzes topics and provides insights for X post generation."""
    
    SUPPORTED_CONTENT_TYPES = ['text/plain', 'application/json']
    
    def __init__(self):
        self.crew_instance = None
        logger.info("TopicAnalyzerAgent initialized")
    
    async def invoke(self, data: dict[str, Any], context_id: str) -> dict:
        """Execute the topic analysis task.
        
        Args:
            data: Dictionary containing 'topic'
            context_id: Context ID for this invocation
        
        Returns:
            Dictionary with 'insights', 'keywords', 'complexity'
        """
        topic = data.get('topic', '')
        
        if not topic:
            raise ValueError("'topic' is required")
        
        logger.info(f"Analyzing topic: {topic[:50]}...")
        
        # Create crew instance
        self.crew_instance = TopicAnalyzerCrew()
        
        try:
            # Execute crew with MCP adapter lifecycle management
            with self.crew_instance.mcp_adapter as tools:
                result = self.crew_instance.crew().kickoff(
                    inputs={"topic": topic}
                )
            
            # Extract insights from CrewOutput
            insights = result.raw if hasattr(result, 'raw') else str(result)
            
            logger.info(f"Topic analysis completed")
            
            # Return structured result
            return {
                "insights": insights,
                "keywords": [],  # Could extract from insights if needed
                "complexity": "Medium"  # Could analyze from insights
            }
            
        finally:
            # Cleanup
            if self.crew_instance:
                self.crew_instance.stop()
                self.crew_instance = None

