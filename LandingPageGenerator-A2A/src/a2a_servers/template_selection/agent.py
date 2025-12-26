"""Layer 3: Business Logic - Template Selection Agent Wrapper"""
from .template_selection_crew import TemplateSelectionCrew


class TemplateSelectionAgent:
    """Wrapper for TemplateSelectionCrew - pure business logic without A2A dependencies"""
    
    async def invoke(self, expanded_idea: str, session_id: str = None) -> str:
        """
        Execute template selection crew
        
        Args:
            expanded_idea: The expanded idea from previous step
            session_id: Optional session identifier
            
        Returns:
            Selected template name as string
        """
        crew_instance = TemplateSelectionCrew()
        
        try:
            inputs = {"idea": expanded_idea}
            
            with crew_instance.mcp_adapter as tools:
                result = await crew_instance.crew().kickoff_async(inputs=inputs)
            
            # Extract template name and clean it
            template_name = str(result).strip()
            return template_name
            
        finally:
            crew_instance.stop()
