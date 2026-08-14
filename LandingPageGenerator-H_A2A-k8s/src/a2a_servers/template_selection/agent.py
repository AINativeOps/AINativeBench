"""Layer 3: Business Logic - Template Selection Agent Wrapper"""
import logging
from .template_selection_autogen import TemplateSelectionAutogen

logger = logging.getLogger(__name__)


class TemplateSelectionAgent:
    """Wrapper for TemplateSelectionAutogen - pure business logic without A2A dependencies"""
    
    def __init__(self):
        logger.info("Initializing TemplateSelectionAgent with AutoGen")
        # Agent instance will be created on first use
        self.agent_instance = None
    
    async def invoke(self, expanded_idea: str, session_id: str = None) -> str:
        """
        Execute template selection with AutoGen
        
        Args:
            expanded_idea: The expanded idea from previous step
            session_id: Optional session identifier
            
        Returns:
            Selected template name as string
        """
        # Create AutoGen instance
        if self.agent_instance is None:
            self.agent_instance = TemplateSelectionAutogen()
        
        try:
            # Execute template selection
            template_name = await self.agent_instance.kickoff(idea=expanded_idea)
            
            # Clean and return template name
            template_name = template_name.strip()
            return template_name
            
        finally:
            # Cleanup - reset instance so it gets recreated on next call
            await self.agent_instance.stop()
            self.agent_instance = None
