"""Compliance Checker Agent - Layer 3: CrewAI Agent Definition"""

import logging
from typing import Any
from dotenv import load_dotenv
from .compliance_checker_crew import ComplianceCheckerCrew

logger = logging.getLogger(__name__)
load_dotenv()


class ComplianceCheckerAgent:
    """Agent that checks SQL queries for security and compliance issues."""
    
    SUPPORTED_CONTENT_TYPES = ['text/plain', 'application/json']
    
    def __init__(self) -> None:
        self.crew_instance = None
        logger.info("ComplianceCheckerAgent initialized")
    
    async def invoke(self, data: dict[str, Any], context_id: str) -> dict:
        """Execute the compliance check task."""
        reviewed_sql = data.get('reviewed_sqlquery', '')
        
        logger.info(f"Checking compliance for SQL: {reviewed_sql[:50]}...")
        
        self.crew_instance = ComplianceCheckerCrew()
        
        try:
            result = self.crew_instance.crew().kickoff(
                inputs={"reviewed_sqlquery": reviewed_sql}
            )
            
            # Extract compliance report from Pydantic output
            if hasattr(result, 'pydantic') and result.pydantic:
                compliance_report = result.pydantic.report
            else:
                # Fallback: parse from raw output
                compliance_report = (
                    result.raw if hasattr(result, 'raw') else str(result)
                ).strip()
            
            logger.info(f"Compliance check completed")
            
            return {
                "compliance_report": compliance_report
            }
            
        finally:
            if self.crew_instance:
                self.crew_instance = None
