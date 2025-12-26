"""
HTML Generator Tool for MCP Server
Helps agents generate production-ready HTML from templates and content.
"""

import re
from pathlib import Path


def generate_html_from_template_and_content(
    template_path: str,
    content_dict: dict,
    output_path: str
) -> str:
    """
    Generate production-ready HTML by replacing template placeholders with real content.
    
    Args:
        template_path: Path to the HTML template file
        content_dict: Dictionary mapping placeholder names to real content
        output_path: Where to save the generated HTML
    
    Returns:
        Success message or error description
    """
    try:
        # Read template
        with open(template_path, 'r', encoding='utf-8') as f:
            html_content = f.read()
        
        # Replace all placeholders with real content
        for placeholder, value in content_dict.items():
            # Handle both {{PLACEHOLDER}} and PLACEHOLDER formats
            pattern1 = f"{{{{{placeholder}}}}}"  # {{PLACEHOLDER}}
            pattern2 = placeholder  # PLACEHOLDER
            
            if pattern1 in html_content:
                html_content = html_content.replace(pattern1, str(value))
            elif pattern2 in html_content:
                html_content = html_content.replace(pattern2, str(value))
        
        # Check for remaining placeholders
        remaining = re.findall(r'\{\{([A-Z_]+)\}\}', html_content)
        if remaining:
            return f"Warning: {len(remaining)} placeholders still remain: {remaining[:5]}"
        
        # Write output
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        return f"Success: Generated HTML saved to {output_path} with 0 placeholders remaining"
        
    except FileNotFoundError as e:
        return f"Error: File not found - {str(e)}"
    except Exception as e:
        return f"Error: {str(e)}"
