"""Job Analysis Agent - Layer 3: Business Logic Wrapper

This module wraps the JobAnalysisCrew for use within the A2A architecture.
It is pure business logic with no A2A dependencies.
"""

from typing import Any, Dict
from .job_analysis_crew import JobAnalysisCrew


class JobAnalysisAgent:
    """Agent wrapper for Job Analysis Crew"""
    
    def __init__(self):
        """Initialize the Job Analysis Agent"""
        self.crew_instance = None
    
    async def invoke(self, inputs: Dict[str, Any]) -> str:
        """Execute job analysis
        
        Args:
            inputs: Dictionary containing:
                - job_title: str
                - company_name: str
                - industry: str
                - description: str
                - technical_requirements: list
                - experience_requirements: list
                - key_skills: str
                - experience_level: str
        
        Returns:
            str: Job analysis result
        """
        self.crew_instance = JobAnalysisCrew()
        
        try:
            # Use MCP adapter context manager
            with self.crew_instance.mcp_adapter:
                result = self.crew_instance.crew().kickoff(inputs=inputs)
            
            # Extract result text
            if hasattr(result, 'raw_output'):
                return str(result.raw_output)
            elif hasattr(result, 'result'):
                return str(result.result)
            else:
                return str(result)
        finally:
            # Clean up
            if self.crew_instance:
                self.crew_instance.stop()
                self.crew_instance = None
