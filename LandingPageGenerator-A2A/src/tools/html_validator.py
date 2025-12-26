"""
Enhanced HTML Validator for generated landing pages.
Validates HTML structure, content quality, SEO basics, and accessibility.
Uses comprehensive scoring system from scoring.py
"""

import re
from pathlib import Path
from typing import Dict, List, Tuple
from html.parser import HTMLParser
import sys

# Add parent directory to path for shared imports
sys.path.insert(0, str(Path(__file__).parent.parent))
from shared.validation_constants import (
    MIN_FILE_SIZE,
    MAX_FILE_SIZE,
    WARN_FILE_SIZE_SMALL,
    WARN_FILE_SIZE_LARGE,
    REQUIRED_HTML_TAGS,
    RECOMMENDED_SEMANTIC_TAGS,
    MIN_CONTENT_LENGTH,
    MIN_SECTION_COUNT,
    MIN_CSS_CLASSES,
)

# Import comprehensive scoring system
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
from scoring import calculate_comprehensive_score


class EnhancedHTMLParser(HTMLParser):
    """Enhanced HTML parser with comprehensive validation"""
    
    def __init__(self):
        super().__init__()
        self.tag_stack = []
        self.errors = []
        self.warnings = []
        
        # Tag tracking
        self.found_tags = set()
        self.required_tags = {tag: False for tag in REQUIRED_HTML_TAGS}
        self.semantic_tags = {tag: 0 for tag in RECOMMENDED_SEMANTIC_TAGS}
        
        # Content tracking
        self.has_meta_viewport = False
        self.has_meta_description = False
        self.title_content = ""
        self.img_without_alt = 0
        self.total_images = 0
        self.external_links = 0
        self.total_text_length = 0
        
        # Structure tracking
        self.section_count = 0
        self.css_classes = set()
        
    def handle_starttag(self, tag, attrs):
        self.tag_stack.append(tag)
        self.found_tags.add(tag)
        
        # Track required tags
        if tag in self.required_tags:
            self.required_tags[tag] = True
        
        # Track semantic tags
        if tag in self.semantic_tags:
            self.semantic_tags[tag] += 1
        
        # Track sections
        if tag == 'section':
            self.section_count += 1
        
        # Extract attributes
        attrs_dict = dict(attrs)
        
        # Check meta tags
        if tag == 'meta':
            name = attrs_dict.get('name', '').lower()
            if name == 'viewport':
                self.has_meta_viewport = True
            elif name == 'description':
                self.has_meta_description = True
        
        # Check images
        if tag == 'img':
            self.total_images += 1
            if 'alt' not in attrs_dict or not attrs_dict['alt'].strip():
                self.img_without_alt += 1
        
        # Track CSS classes
        if 'class' in attrs_dict:
            classes = attrs_dict['class'].split()
            self.css_classes.update(classes)
        
        # Check external links
        if tag == 'a':
            href = attrs_dict.get('href', '')
            if href.startswith('http://') or href.startswith('https://'):
                self.external_links += 1
            
    def handle_endtag(self, tag):
        if self.tag_stack:
            if self.tag_stack[-1] == tag:
                self.tag_stack.pop()
            else:
                # Mismatched tag
                expected = self.tag_stack[-1] if self.tag_stack else "none"
                self.errors.append(f"Mismatched closing tag: expected </{expected}>, got </{tag}>")
    
    def handle_data(self, data):
        # Track text content
        clean_data = data.strip()
        if clean_data:
            self.total_text_length += len(clean_data)
            
            # Track title content
            if self.tag_stack and self.tag_stack[-1] == 'title':
                self.title_content += clean_data
    
    def validate(self):
        """Comprehensive validation check"""
        # Check unclosed tags
        if self.tag_stack:
            self.errors.append(f"Unclosed tags: {', '.join(self.tag_stack)}")
        
        # Check required tags
        missing_required = [tag for tag, found in self.required_tags.items() if not found]
        if missing_required:
            self.errors.append(f"Missing required tags: {', '.join(missing_required)}")
        
        # Check title
        if not self.title_content:
            self.errors.append("Page title is empty")
        elif len(self.title_content) < 10:
            self.warnings.append("Page title is very short (< 10 chars)")
        elif len(self.title_content) > 60:
            self.warnings.append("Page title is long (> 60 chars), may be truncated in search results")
        
        # Check meta viewport (for responsive design)
        if not self.has_meta_viewport:
            self.warnings.append("Missing meta viewport tag (impacts mobile responsiveness)")
        
        # Check meta description (for SEO)
        if not self.has_meta_description:
            self.warnings.append("Missing meta description tag (impacts SEO)")
        
        # Check semantic HTML5
        semantic_count = sum(self.semantic_tags.values())
        if semantic_count == 0:
            self.warnings.append("No semantic HTML5 tags used (header, main, section, etc.)")
        
        # Check images
        if self.total_images > 0 and self.img_without_alt > 0:
            self.warnings.append(
                f"{self.img_without_alt} image(s) missing alt attribute (accessibility issue)"
            )
        
        # Check content length
        if self.total_text_length < MIN_CONTENT_LENGTH:
            self.warnings.append(f"Content is short (< {MIN_CONTENT_LENGTH} chars)")
        
        # Check sections
        if self.section_count < MIN_SECTION_COUNT:
            self.warnings.append("Page has few/no sections (consider using <section> tags)")
        
        return len(self.errors) == 0


def check_template_structure_match(html_content: str, template_path: Path = None) -> Tuple[bool, float, List[str]]:
    """
    Check if generated HTML follows the template structure.
    
    Args:
        html_content: Generated HTML content
        template_path: Path to reference template (optional)
    
    Returns:
        Tuple of (matches: bool, match_score: float, missing_sections: List[str])
    """
    # If no template provided, do basic section checks
    common_sections = ['hero', 'features', 'pricing', 'cta', 'footer']
    
    if template_path and template_path.exists():
        try:
            with open(template_path, 'r', encoding='utf-8') as f:
                template_content = f.read()
            
            # Extract section comments from template
            template_sections = re.findall(r'<!--\s*(.+?)\s*(?:Section|-->)', template_content, re.IGNORECASE)
            template_sections = [s.strip().lower() for s in template_sections if s.strip()]
            
            if template_sections:
                common_sections = template_sections
        except:
            pass  # Use default sections if template read fails
    
    # Check which sections exist in generated HTML
    missing_sections = []
    found_sections = []
    
    html_lower = html_content.lower()
    for section in common_sections:
        # Check for section in comments or class names
        if f'<!-- {section}' in html_lower or f'id="{section}"' in html_lower or f'class="{section}"' in html_lower:
            found_sections.append(section)
        else:
            missing_sections.append(section)
    
    # Calculate match score (percentage of sections present)
    match_score = len(found_sections) / len(common_sections) if common_sections else 1.0
    matches = match_score >= 0.6  # At least 60% of sections should be present
    
    return matches, match_score, missing_sections


def validate_html_file(html_path: Path, template_path: Path = None) -> Dict:
    """
    Enhanced HTML validation with comprehensive checks.
    
    Returns:
        dict: Detailed validation results with scores and recommendations
    """
    results = {
        "file_exists": False,
        "file_size": 0,
        "placeholders_replaced": True,
        "unreplaced_placeholders": [],
        "html_structure_valid": False,
        "has_required_tags": False,
        "has_styling": False,
        "syntax_errors": [],
        "warnings": [],
        "score": 0,
        "max_score": 100,
        "grade": "F",
        "passed": False,
        "details": {},
        "recommendations": []
    }
    
    # Check if file exists
    if not html_path.exists():
        results["syntax_errors"].append("HTML file not found")
        return results
    
    results["file_exists"] = True
    results["file_size"] = html_path.stat().st_size
    
    # Read HTML content
    try:
        with open(html_path, 'r', encoding='utf-8') as f:
            html_content = f.read()
    except Exception as e:
        results["syntax_errors"].append(f"Error reading file: {str(e)}")
        return results
    
    # === File Size Validation ===
    if results["file_size"] < MIN_FILE_SIZE:
        results["warnings"].append(f"File size is very small (< {MIN_FILE_SIZE/1024:.1f}KB), may be incomplete")
    elif results["file_size"] < WARN_FILE_SIZE_SMALL:
        results["warnings"].append(f"File size is small (< {WARN_FILE_SIZE_SMALL/1024:.1f}KB)")
    elif results["file_size"] > MAX_FILE_SIZE:
        results["syntax_errors"].append(f"File size exceeds limit (> {MAX_FILE_SIZE/1024:.1f}KB)")
    elif results["file_size"] > WARN_FILE_SIZE_LARGE:
        results["warnings"].append(f"File size is large (> {WARN_FILE_SIZE_LARGE/1024:.1f}KB)")
    
    # === Placeholder Validation ===
    placeholder_pattern = r'\{\{([A-Z_]+)\}\}'
    unreplaced = re.findall(placeholder_pattern, html_content)
    if unreplaced:
        results["placeholders_replaced"] = False
        results["unreplaced_placeholders"] = list(set(unreplaced))
        results["syntax_errors"].append(
            f"Found {len(set(unreplaced))} unreplaced placeholders"
        )
    
    # === Template Structure Validation ===
    template_matches, template_match_score, missing_sections = check_template_structure_match(
        html_content, template_path
    )
    results["template_structure_match"] = template_matches
    results["template_match_score"] = round(template_match_score * 100, 1)
    results["missing_template_sections"] = missing_sections
    
    if not template_matches:
        results["warnings"].append(
            f"Missing {len(missing_sections)} template section(s): {', '.join(missing_sections)}"
        )
    
    # === Styling Validation ===
    # Check for Tailwind CDN or inline styles
    has_tailwind = 'cdn.tailwindcss.com' in html_content or 'tailwindcss' in html_content
    has_inline_css = '<style' in html_content
    has_css_link = 'rel="stylesheet"' in html_content
    
    if has_tailwind or has_inline_css or has_css_link:
        results["has_styling"] = True
    else:
        results["warnings"].append("No styling detected (no Tailwind CDN, inline CSS, or external stylesheet)")
    
    # === HTML Structure Validation ===
    parser = EnhancedHTMLParser()
    try:
        parser.feed(html_content)
        results["html_structure_valid"] = parser.validate()
        
        # Required tags check
        results["has_required_tags"] = all(parser.required_tags.values())
        
        # Collect errors and warnings
        results["syntax_errors"].extend(parser.errors)
        results["warnings"].extend(parser.warnings)
        
    except Exception as e:
        results["syntax_errors"].append(f"HTML parsing error: {str(e)}")
    
    # === Additional Content Checks ===
    
    # Check for empty paragraphs
    empty_p_count = html_content.count('<p></p>') + html_content.count('<p> </p>')
    if empty_p_count > 0:
        results["warnings"].append(f"Found {empty_p_count} empty paragraph(s)")
    
    # Check for inline styles (not recommended)
    inline_style_count = html_content.count('style="')
    if inline_style_count > 10:
        results["warnings"].append(
            f"Found {inline_style_count} inline styles (consider using CSS classes)"
        )
    
    # Check for broken links (placeholder checks)
    if 'href="#"' in html_content:
        placeholder_links = html_content.count('href="#"')
        if placeholder_links > 5:
            results["warnings"].append(
                f"Found {placeholder_links} placeholder links (href='#')"
            )
    
    # === Prepare Detailed Breakdown (BEFORE scoring) ===
    # Scoring system needs this data to calculate scores
    results["details"] = {
        "file_validation": {
            "exists": results["file_exists"],
            "size_bytes": results["file_size"],
            "size_kb": round(results["file_size"] / 1024, 2),
            "size_status": "ok" if MIN_FILE_SIZE <= results["file_size"] <= MAX_FILE_SIZE else "warning"
        },
        "placeholder_validation": {
            "all_replaced": results["placeholders_replaced"],
            "unreplaced_count": len(results["unreplaced_placeholders"]),
            "unreplaced_list": results["unreplaced_placeholders"]
        },
        "structure_validation": {
            "valid_syntax": results["html_structure_valid"],
            "has_required_tags": results["has_required_tags"],
            "has_styling": results["has_styling"],
            "required_tags_found": parser.required_tags if parser else {},
            "semantic_tags_count": sum(parser.semantic_tags.values()) if parser else 0
        },
        "content_quality": {
            "total_text_length": parser.total_text_length if parser else 0,
            "section_count": parser.section_count if parser else 0,
            "css_classes_count": len(parser.css_classes) if parser else 0,
            "images_total": parser.total_images if parser else 0,
            "images_without_alt": parser.img_without_alt if parser else 0
        },
        "seo_basics": {
            "has_title": parser.title_content != "" if parser else False,
            "title_length": len(parser.title_content) if parser else 0,
            "has_meta_description": parser.has_meta_description if parser else False,
            "has_meta_viewport": parser.has_meta_viewport if parser else False
        },
        "quality_checks": {
            "errors": results["syntax_errors"],
            "warnings": results["warnings"],
            "recommendations": results["recommendations"]
        }
    }
    
    # === Calculate Comprehensive Score ===
    # NOW we can call scoring (details are ready)
    scoring_result = calculate_comprehensive_score(results)
    
    # Update results with scoring data
    results["score"] = scoring_result["total_score"]
    results["grade"] = scoring_result["grade"]
    results["passed"] = scoring_result["passed"]
    results["scoring_breakdown"] = scoring_result["breakdown"]
    results["performance_level"] = scoring_result["performance_level"]
    
    # Add recommendations from scoring system
    results["recommendations"].extend(scoring_result["summary"]["improvement_suggestions"])
    
    # === Additional Recommendations ===
    if not results["placeholders_replaced"]:
        results["recommendations"].append(
            "Replace all template placeholders with actual content"
        )
    
    if parser and parser.semantic_tags and sum(parser.semantic_tags.values()) == 0:
        results["recommendations"].append(
            "Use semantic HTML5 tags (<header>, <main>, <section>, <footer>) for better structure"
        )
    
    if parser and parser.img_without_alt > 0:
        results["recommendations"].append(
            f"Add alt attributes to {parser.img_without_alt} image(s) for accessibility"
        )
    
    if parser and not parser.has_meta_viewport:
        results["recommendations"].append(
            'Add <meta name="viewport" content="width=device-width, initial-scale=1.0"> for mobile responsiveness'
        )
    
    if parser and not parser.has_meta_description:
        results["recommendations"].append(
            'Add <meta name="description" content="..."> for better SEO'
        )
    
    if parser and len(parser.css_classes) < MIN_CSS_CLASSES:
        results["recommendations"].append(
            "Add more CSS classes for better styling"
        )
    
    return results


def generate_validation_report(results: Dict) -> str:
    """Generate human-readable validation report"""
    
    report = []
    report.append("=" * 70)
    report.append("HTML VALIDATION REPORT (Enhanced)")
    report.append("=" * 70)
    report.append("")
    
    # Overall score
    status_emoji = "✅" if results["passed"] else "❌"
    report.append(
        f"{status_emoji} Overall Score: {results['score']}/{results['max_score']} "
        f"(Grade: {results['grade']}) - {'PASSED' if results['passed'] else 'FAILED'}"
    )
    report.append("")
    
    # File validation
    report.append("📁 FILE VALIDATION")
    if results["file_exists"]:
        report.append(
            f"  ✅ File exists ({results['details']['file_validation']['size_kb']} KB)"
        )
    else:
        report.append("  ❌ File not found")
    report.append("")
    
    # Placeholder validation
    report.append("🔤 PLACEHOLDER VALIDATION")
    if results["placeholders_replaced"]:
        report.append("  ✅ All placeholders replaced")
    else:
        report.append(
            f"  ❌ {results['details']['placeholder_validation']['unreplaced_count']} "
            "placeholders not replaced:"
        )
        for placeholder in results["unreplaced_placeholders"][:5]:  # Show first 5
            report.append(f"     - {{{{{placeholder}}}}}")
        if len(results["unreplaced_placeholders"]) > 5:
            report.append(f"     ... and {len(results['unreplaced_placeholders']) - 5} more")
    report.append("")
    
    # Structure validation
    report.append("🏗️  STRUCTURE VALIDATION")
    if results["html_structure_valid"]:
        report.append("  ✅ HTML syntax is valid")
    else:
        report.append("  ❌ HTML syntax errors detected")
    
    if results["has_required_tags"]:
        report.append("  ✅ All required tags present")
    else:
        report.append("  ❌ Missing required HTML tags")
    
    if results["has_styling"]:
        report.append("  ✅ Styling detected")
    else:
        report.append("  ⚠️  No styling detected")
    
    semantic_count = results["details"]["structure_validation"]["semantic_tags_count"]
    if semantic_count > 0:
        report.append(f"  ✅ Using {semantic_count} semantic HTML5 tag(s)")
    else:
        report.append("  ⚠️  No semantic HTML5 tags used")
    report.append("")
    
    # Content quality
    report.append("📊 CONTENT QUALITY")
    content = results["details"]["content_quality"]
    report.append(f"  • Text length: {content['total_text_length']} characters")
    report.append(f"  • Sections: {content['section_count']}")
    report.append(f"  • CSS classes: {content['css_classes_count']}")
    report.append(f"  • Images: {content['images_total']}")
    if content['images_without_alt'] > 0:
        report.append(f"    ⚠️  {content['images_without_alt']} image(s) missing alt attribute")
    report.append("")
    
    # SEO basics
    report.append("🔍 SEO BASICS")
    seo = results["details"]["seo_basics"]
    if seo['has_title']:
        report.append(f"  ✅ Page title present ({seo['title_length']} chars)")
    else:
        report.append("  ❌ Page title missing")
    
    report.append(f"  {'✅' if seo['has_meta_description'] else '❌'} Meta description")
    report.append(f"  {'✅' if seo['has_meta_viewport'] else '❌'} Meta viewport (responsive)")
    report.append("")
    
    # Errors
    if results["syntax_errors"]:
        report.append("❌ ERRORS:")
        for error in results["syntax_errors"][:10]:  # Show first 10
            report.append(f"  • {error}")
        if len(results["syntax_errors"]) > 10:
            report.append(f"  ... and {len(results['syntax_errors']) - 10} more errors")
        report.append("")
    
    # Warnings
    if results["warnings"]:
        report.append("⚠️  WARNINGS:")
        for warning in results["warnings"][:10]:  # Show first 10
            report.append(f"  • {warning}")
        if len(results["warnings"]) > 10:
            report.append(f"  ... and {len(results['warnings']) - 10} more warnings")
        report.append("")
    
    # Recommendations
    if results["recommendations"]:
        report.append("💡 RECOMMENDATIONS:")
        for rec in results["recommendations"]:
            report.append(f"  • {rec}")
        report.append("")
    
    report.append("=" * 70)
    
    return "\n".join(report)


def create_no_html_validation_report(reason: str = "HTML file was not generated") -> Dict:
    """
    Create a validation report for missing HTML file (0 score)
    
    Args:
        reason: Reason why HTML file is missing
        
    Returns:
        Dict: Validation report with 0 score and detailed failure information
    """
    return {
        "file_exists": False,
        "file_size": 0,
        "placeholders_replaced": False,
        "unreplaced_placeholders": [],
        "html_structure_valid": False,
        "has_required_tags": False,
        "has_styling": False,
        "syntax_errors": [
            reason
        ],
        "warnings": [
            "No HTML file was generated by the LLM",
            "The agent may have failed to call the write_file_with_content tool",
            "Check if the LLM model is compatible with function calling"
        ],
        "score": 0,
        "max_score": 100,
        "grade": "F",
        "passed": False,
        "failure_reason": reason,
        "details": {
            "file_validation": {
                "exists": False,
                "size_bytes": 0,
                "size_kb": 0,
                "size_status": "missing"
            },
            "placeholder_validation": {
                "all_replaced": False,
                "unreplaced_count": 0,
                "unreplaced_list": []
            },
            "structure_validation": {
                "valid_syntax": False,
                "has_required_tags": False,
                "has_styling": False,
                "required_tags_found": {
                    "html": False,
                    "head": False,
                    "body": False,
                    "title": False
                },
                "semantic_tags_count": 0
            },
            "content_quality": {
                "total_text_length": 0,
                "section_count": 0,
                "css_classes_count": 0,
                "images_total": 0,
                "images_without_alt": 0
            },
            "seo_basics": {
                "has_title": False,
                "title_length": 0,
                "has_meta_description": False,
                "has_meta_viewport": False
            },
            "quality_checks": {
                "errors": [
                    reason,
                    "HTML file does not exist",
                    "Cannot validate structure without file"
                ],
                "warnings": [
                    "No HTML file was generated by the LLM",
                    "The agent may have failed to call the write_file_with_content tool",
                    "Check if the LLM model is compatible with function calling",
                    "Review the Langfuse trace to see if tools were called",
                    "Consider switching to a model with better function calling support (e.g., GPT-4)"
                ],
                "recommendations": [
                    "Verify that the LLM model supports function/tool calling",
                    "Check the agent's prompt to ensure it instructs tool usage",
                    "Review the MCP server logs for any errors",
                    "Try using a different LLM model (GPT-4, Claude, etc.)",
                    "Increase temperature or adjust model parameters if the agent is too conservative"
                ]
            }
        },
        "recommendations": [
            "Verify that the LLM model supports function/tool calling",
            "Check the agent's prompt to ensure it instructs tool usage",
            "Review the MCP server logs for any errors",
            "Try using a different LLM model (GPT-4, Claude, etc.)",
            "Check the Langfuse trace for execution details"
        ],
        "template_structure_match": False,
        "template_match_score": 0,
        "missing_template_sections": ["all"],
        "scoring_breakdown": {
            "file_integrity": {
                "score": 0,
                "max": 3,
                "breakdown": {
                    "file_exists": 0,
                    "valid_size": 0
                }
            },
            "placeholder_replacement": {
                "score": 0,
                "max": 7,
                "breakdown": {
                    "no_placeholders": 0
                }
            },
            "template_structure": {
                "score": 0,
                "max": 10,
                "breakdown": {
                    "no_match": 0
                }
            },
            "html_semantic_quality": {
                "score": 0,
                "max": 15,
                "breakdown": {
                    "semantic_tags": 0,
                    "heading_hierarchy": 0,
                    "landmark_roles": 0
                }
            },
            "html_syntax_quality": {
                "score": 0,
                "max": 8,
                "breakdown": {
                    "valid_syntax": 0,
                    "required_tags": 0
                }
            },
            "content_quality": {
                "score": 0,
                "max": 20,
                "breakdown": {
                    "text_length": 0,
                    "section_count": 0,
                    "content_depth": 0
                }
            },
            "marketing_quality": {
                "score": 0,
                "max": 12,
                "breakdown": {
                    "cta_quality": 0,
                    "value_props": 0,
                    "social_proof": 0
                }
            },
            "responsive_design": {
                "score": 0,
                "max": 10,
                "breakdown": {
                    "breakpoint_usage": 0,
                    "mobile_first": 0,
                    "flex_grid": 0
                }
            },
            "seo_optimization": {
                "score": 0,
                "max": 10,
                "breakdown": {
                    "meta_tags": 0,
                    "heading_structure": 0,
                    "content_keywords": 0
                }
            },
            "accessibility": {
                "score": 0,
                "max": 5,
                "breakdown": {
                    "image_alts": 0,
                    "aria_usage": 0,
                    "color_contrast": 0
                }
            }
        },
        "performance_level": "Failed - No HTML Generated"
    }
