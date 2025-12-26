"""Layer 3: Business Logic - Idea Expansion Agent Wrapper"""
from .idea_expansion_crew import IdeaExpansionCrew


class IdeaExpansionAgent:
    """Wrapper for IdeaExpansionCrew - pure business logic without A2A dependencies"""
    
    async def invoke(self, idea: str, session_id: str = None) -> str:
        """
        Execute idea expansion crew
        
        Args:
            idea: User's idea to expand
            session_id: Optional session identifier
            
        Returns:
            Expanded idea as string
        """
        crew_instance = IdeaExpansionCrew()
        
        try:
            inputs = {"idea": idea}
            
            with crew_instance.mcp_adapter as tools:
                result = await crew_instance.crew().kickoff_async(inputs=inputs)
            
            return str(result)
            
        finally:
            crew_instance.stop()
