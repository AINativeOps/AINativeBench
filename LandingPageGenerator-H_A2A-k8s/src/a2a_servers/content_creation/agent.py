"""Layer 3: Business Logic - Content Creation Agent Wrapper"""
from pathlib import Path

from .content_creation_crew import ContentCreationCrew


class ContentCreationAgent:
    """Wrapper for ContentCreationCrew - pure business logic without A2A dependencies"""
    
    async def invoke(self, expanded_idea: str, template_path: str, output_path: str, session_id: str = None) -> dict:
        """
        Execute content creation crew
        
        Args:
            expanded_idea: The expanded idea from previous step
            template_path: Path to the selected template
            output_path: Path where to save the generated HTML
            session_id: Optional session identifier
            
        Returns:
            Dictionary with generation status and output path
        """
        crew_instance = ContentCreationCrew()
        
        try:
            inputs = {
                "expanded_idea": expanded_idea,
                "template_path": template_path,
                "output_path": output_path,
            }
            
            with crew_instance.mcp_adapter as tools:
                result = await crew_instance.crew().kickoff_async(inputs=inputs)

            # Extract HTML content from the crew result
            html_content = ""
            if hasattr(result, 'raw'):
                html_content = str(result.raw)
            elif hasattr(result, 'result'):
                html_content = str(result.result)
            else:
                html_content = str(result)

            # Return HTML to orchestrator (cross-pod filesystem incompatible)
            return {
                "success": True,
                "html": html_content,
                "output_path": output_path,
                "message": "Content generation completed"
            }
            
        finally:
            crew_instance.stop()
