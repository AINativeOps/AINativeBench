"""Result Interpreter Agent - Layer 3: AutoGen Agent Definition"""

import logging
from typing import Any
from dotenv import load_dotenv
from .result_interpreter_autogen import ResultInterpreterAutogen

logger = logging.getLogger(__name__)
load_dotenv()


class ResultInterpreterAgent:
    """Agent that interprets SQL query results for business users."""
    
    SUPPORTED_CONTENT_TYPES = ['text/plain', 'application/json']
    
    def __init__(self) -> None:
        self.agent_instance = None
        logger.info("ResultInterpreterAgent initialized with AutoGen")
    
    async def invoke(self, data: dict[str, Any], context_id: str) -> dict:
        """Execute the result interpretation task."""
        user_input = data.get('user_input', '')
        reviewed_sql = data.get('reviewed_sqlquery', '')
        query_result = data.get('query_result', '')
        
        logger.info(f"Interpreting results for: {user_input[:50]}...")
        
        self.agent_instance = ResultInterpreterAutogen()
        
        try:
            # Execute AutoGen agent
            interpretation = await self.agent_instance.kickoff_async(
                inputs={
                    "user_input": user_input,
                    "reviewed_sqlquery": reviewed_sql,
                    "query_result": query_result
                }
            )
            
            # Extract data from QueryInterpretation object
            result_data = {
                "title": interpretation.title,
                "summary": interpretation.summary,
                "insights": interpretation.insights,
                "recommendations": interpretation.recommendations
            }
            
            logger.info(f"Result interpretation completed")
            
            return result_data
            
        finally:
            if self.agent_instance:
                await self.agent_instance.stop()
                self.agent_instance = None
