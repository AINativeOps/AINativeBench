"""Post Reviewer Agent - A2A Wrapper for X Post Quality Validation"""

import logging
from typing import Any

from dotenv import load_dotenv
from .post_review_crew import PostReviewCrew

logger = logging.getLogger(__name__)
load_dotenv()


class PostReviewerAgent:
    """Agent that reviews and validates Shakespeare X posts."""
    
    SUPPORTED_CONTENT_TYPES = ['text/plain', 'application/json']
    
    def __init__(self):
        self.crew_instance = None
        logger.info("PostReviewerAgent initialized")
    
    async def invoke(self, data: dict[str, Any], context_id: str) -> dict:
        """Execute the post review task.
        
        Args:
            data: Dictionary containing 'x_post'
            context_id: Context ID for this invocation
        
        Returns:
            Dictionary with 'valid' (bool) and 'feedback' (str)
        """
        x_post = data.get('x_post', '')
        
        if not x_post:
            raise ValueError("'x_post' is required")
        
        logger.info(f"Reviewing X post: {len(x_post)} characters")
        
        # Create crew instance
        self.crew_instance = PostReviewCrew()
        
        try:
            # Execute crew with MCP adapter lifecycle management
            with self.crew_instance.mcp_adapter as tools:
                result = self.crew_instance.crew().kickoff(
                    inputs={"x_post": x_post}
                )
            
            # Extract validation result from CrewOutput
            # Priority 1: Use pydantic output if available
            if hasattr(result, 'pydantic') and result.pydantic:
                logger.info(f"Review result: valid={result.pydantic.valid}")
                return {
                    "valid": result.pydantic.valid,
                    "feedback": result.pydantic.feedback or ""
                }
            
            # Priority 2: Try to parse from raw output
            elif hasattr(result, 'raw'):
                import json
                try:
                    raw_content = str(result.raw).strip()
                    if raw_content.startswith('{') and raw_content.endswith('}'):
                        parsed = json.loads(raw_content)
                        return {
                            "valid": parsed.get("valid", False),
                            "feedback": parsed.get("feedback", "Unable to parse feedback")
                        }
                except json.JSONDecodeError:
                    pass
            
            # Fallback: return negative result
            logger.warning("Could not extract validation result, returning negative")
            return {
                "valid": False,
                "feedback": "Review failed: Unable to extract validation result"
            }
            
        finally:
            # Cleanup
            if self.crew_instance:
                self.crew_instance.stop()
                self.crew_instance = None

