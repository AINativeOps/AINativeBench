"""Result Interpreter Agent - Layer 3: CrewAI Agent Definition"""

import logging
from typing import Any
from dotenv import load_dotenv
from .result_interpreter_crew import ResultInterpreterCrew

logger = logging.getLogger(__name__)
load_dotenv()


class ResultInterpreterAgent:
    """Agent that interprets SQL query results for business users."""
    
    SUPPORTED_CONTENT_TYPES = ['text/plain', 'application/json']
    
    def __init__(self) -> None:
        self.crew_instance = None
        logger.info("ResultInterpreterAgent initialized")
    
    async def invoke(self, data: dict[str, Any], context_id: str) -> dict:
        """Execute the result interpretation task."""
        user_input = data.get('user_input', '')
        reviewed_sql = data.get('reviewed_sqlquery', '')
        query_result = data.get('query_result', '')
        
        logger.info(f"Interpreting results for: {user_input[:50]}...")
        
        self.crew_instance = ResultInterpreterCrew()
        
        try:
            with self.crew_instance.mcp_adapter as tools:
                result = self.crew_instance.crew().kickoff(
                    inputs={
                        "user_input": user_input,
                        "reviewed_sqlquery": reviewed_sql,
                        "query_result": query_result
                    }
                )
            
            # Extract interpretation from Pydantic output
            if hasattr(result, 'pydantic') and result.pydantic:
                interpretation = result.pydantic
                result_data = {
                    "title": interpretation.title,
                    "summary": interpretation.summary,
                    "insights": interpretation.insights,
                    "recommendations": interpretation.recommendations
                }
            else:
                # Fallback: parse from raw output
                interpretation_text = (
                    result.raw if hasattr(result, 'raw') else str(result)
                ).strip()
                result_data = {
                    "title": "Query Results Interpretation",
                    "summary": interpretation_text,
                    "insights": "",
                    "recommendations": ""
                }
            
            logger.info(f"Result interpretation completed")
            
            return result_data
            
        finally:
            if self.crew_instance:
                self.crew_instance.stop()
                self.crew_instance = None
