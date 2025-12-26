"""SQL Generation Agent - Layer 3: CrewAI Agent Definition"""

import logging
from typing import Any
from dotenv import load_dotenv
from .sql_generation_crew import SQLGenerationCrew
from tools.db_helper import clean_sql_query

logger = logging.getLogger(__name__)
load_dotenv()


class SQLGenerationAgent:
    """Agent that generates and reviews SQL queries from natural language."""
    
    SUPPORTED_CONTENT_TYPES = ['text/plain', 'application/json']
    
    def __init__(self) -> None:
        self.crew_instance = None
        logger.info("SQLGenerationAgent initialized")
    
    async def invoke(self, data: dict[str, Any], context_id: str) -> dict:
        """Execute the SQL generation and review task."""
        user_input = data.get('user_input', '')
        previous_attempts_context = data.get('previous_attempts_context', '')
        
        logger.info(f"Generating SQL for: {user_input[:50]}...")
        if previous_attempts_context:
            logger.info(f"  With context from previous attempts")
        
        self.crew_instance = SQLGenerationCrew()
        
        try:
            with self.crew_instance.mcp_adapter as tools:
                # Build inputs with context if available
                inputs = {"user_input": user_input}
                if previous_attempts_context:
                    inputs["previous_attempts_context"] = previous_attempts_context
                else:
                    inputs["previous_attempts_context"] = ""  # Empty string for first attempt
                
                result = self.crew_instance.crew().kickoff(inputs=inputs)
            
            # Extract reviewed SQL from Pydantic output
            if hasattr(result, 'pydantic') and result.pydantic:
                reviewed_sql = clean_sql_query(result.pydantic.reviewed_sqlquery)
            else:
                # Fallback: parse from raw output
                reviewed_sql = clean_sql_query(
                    result.raw if hasattr(result, 'raw') else str(result)
                )
            
            logger.info(f"SQL generation completed: {reviewed_sql[:50]}...")
            
            return {
                "reviewed_sqlquery": reviewed_sql
            }
            
        finally:
            if self.crew_instance:
                self.crew_instance.stop()
                self.crew_instance = None
