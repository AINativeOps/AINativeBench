"""Candidate Evaluation Agent - Layer 3: Business Logic Wrapper

This module wraps the CandidateEvaluationCrew for use within the A2A architecture.
It is pure business logic with no A2A dependencies.
"""

from typing import Any, Dict
from .candidate_evaluation_crew import CandidateEvaluationCrew


class CandidateEvaluationAgent:
    """Agent wrapper for Candidate Evaluation Crew"""
    
    def __init__(self):
        """Initialize the Candidate Evaluation Agent"""
        self.crew_instance = None
    
    async def invoke(self, inputs: Dict[str, Any]) -> str:
        """Execute candidate evaluation
        
        Args:
            inputs: Dictionary containing:
                - job_title: str
                - company_name: str
                - job_analysis_result: str
                - candidates_pool: list
        
        Returns:
            str: Candidate evaluation result
        """
        self.crew_instance = CandidateEvaluationCrew()
        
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
