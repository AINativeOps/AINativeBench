"""Post Reviewer Agent - A2A Wrapper for X Post Quality Validation"""

import logging
from typing import Any

from dotenv import load_dotenv
from .post_review_autogen import PostReviewAutogen

logger = logging.getLogger(__name__)
load_dotenv()


class PostReviewerAgent:
    """Agent that reviews and validates Shakespeare X posts."""
    
    SUPPORTED_CONTENT_TYPES = ['text/plain', 'application/json']
    
    def __init__(self):
        self.agent_instance = None
        logger.info("PostReviewerAgent initialized with AutoGen")
    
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
        
        # Create AutoGen agent instance
        self.agent_instance = PostReviewAutogen()
        
        try:
            # Execute AutoGen verification (direct call, no context manager)
            verification_result = await self.agent_instance.kickoff(x_post=x_post)
            
            logger.info(f"Review result: valid={verification_result.valid}")
            
            # Return as dictionary
            return {
                "valid": verification_result.valid,
                "feedback": verification_result.feedback or ""
            }
            
        finally:
            # Async cleanup
            if self.agent_instance:
                await self.agent_instance.stop()
                self.agent_instance = None

