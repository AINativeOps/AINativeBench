"""Compliance Checker Agent - Layer 3: LangGraph Agent Definition"""

import logging
from typing import Any
from dotenv import load_dotenv
from .compliance_checker_langgraph import ComplianceCheckerGraph
import os

logger = logging.getLogger(__name__)
load_dotenv()


class ComplianceCheckerAgent:
    """Agent that checks SQL queries for security and compliance issues."""
    
    SUPPORTED_CONTENT_TYPES = ['text/plain', 'application/json']
    
    def __init__(self) -> None:
        logger.info("Initializing ComplianceCheckerAgent with LangGraph")
        # Graph will be instantiated per request to ensure clean state
        self.mcp_server_url = os.environ.get(
            "MCP_SERVER_URL", "http://127.0.0.1:8123/sse"
        )
    
    async def invoke(self, data: dict[str, Any], context_id: str) -> dict:
        """Execute the compliance check task."""
        reviewed_sql = data.get('reviewed_sqlquery', '')
        
        logger.info(f"Checking compliance for SQL: {reviewed_sql[:50]}...")
        
        # Create new graph instance for this request
        graph_instance = ComplianceCheckerGraph(mcp_server_url=self.mcp_server_url)
        
        try:
            # Execute graph
            result = await graph_instance.kickoff_async(
                inputs={"reviewed_sqlquery": reviewed_sql}
            )
            
            # Extract compliance report from Pydantic output
            if hasattr(result, 'pydantic') and result.pydantic:
                compliance_report = result.pydantic.report
            else:
                # Fallback: convert to string
                compliance_report = str(result).strip()
            
            logger.info(f"Compliance check completed")
            
            return {
                "compliance_report": compliance_report
            }
            
        finally:
            # Clean up graph resources
            graph_instance.stop()
