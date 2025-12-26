"""Interview Communication Agent - Layer 3: Business Logic Wrapper

This module wraps the InterviewCommunicationAutogen for use within the A2A architecture.
It is pure business logic with no A2A dependencies.

Migrated from CrewAI to AutoGen while maintaining the same interface.
"""

import logging
from typing import Any, Dict
from .interview_communication_autogen import InterviewCommunicationAutogen

logger = logging.getLogger(__name__)


class InterviewCommunicationAgent:
    """Agent wrapper for Interview Communication (AutoGen implementation)"""
    
    def __init__(self):
        """Initialize the Interview Communication Agent"""
        logger.info("Initializing InterviewCommunicationAgent with AutoGen")
        self.agent_instance = None
    
    async def invoke(self, inputs: Dict[str, Any]) -> str:
        """Execute interview materials preparation
        
        Args:
            inputs: Dictionary containing:
                - job_title: str
                - company_name: str
                - job_analysis_result: str (optional)
                - candidate_evaluation_result: str (optional)
        
        Returns:
            str: Interview materials and communication templates
        """
        # Create AutoGen agent instance
        self.agent_instance = InterviewCommunicationAutogen()
        
        try:
            # Execute interview preparation
            # AutoGen doesn't require context manager for MCP tools
            result = await self.agent_instance.kickoff(inputs=inputs)
            
            return str(result)
        finally:
            # Clean up (async)
            if self.agent_instance:
                await self.agent_instance.stop()
                self.agent_instance = None
