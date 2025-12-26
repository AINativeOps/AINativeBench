"""
Landing Page Scoring System - Scientific and Comprehensive
==========================================================

Evaluates generated HTML landing pages across 6 dimensions with fine-grained scoring.
"""

from typing import Dict, Any, Tuple


# ============================================================================
# SCORING WEIGHTS - Total: 100 points
# ============================================================================

SCORING_WEIGHTS = {
    "file_integrity": {
        "weight": 3,  # Reduced from 5 (basic item downweighted)
        "description": "File exists and is readable",
        "breakdown": {
            "file_exists": 2,
            "valid_size": 1,
        }
    },
    "placeholder_replacement": {
        "weight": 7,  # Reduced from 15 (basic item downweighted)
        "description": "All template placeholders replaced with real content",
        "breakdown": {
            "no_placeholders": 7,
            "partial": 3.5,  # If 50%+ replaced
        }
    },
    "template_structure": {
        "weight": 10,  # Significantly reduced from 25 (template matching downweighted)
        "description": "Matches template structure and sections",
        "breakdown": {
            "perfect_match": 10,
            "good_match": 7.5,  # 75%+ sections
            "fair_match": 5.0,    # 50%+ sections
            "poor_match": 2.5,   # 25%+ sections
        }
    },
    "html_semantic_quality": {
        "weight": 15,  # New! Semantic quality
        "description": "Semantic HTML structure and best practices",
        "breakdown": {
            "semantic_tags": 8,      # header, main, nav, footer, etc.
            "heading_hierarchy": 4,  # H1-H6 hierarchy
            "landmark_roles": 3,     # ARIA landmarks
        }
    },
    "html_syntax_quality": {
        "weight": 8,  # Split from original html_quality
        "description": "Valid HTML syntax",
        "breakdown": {
            "valid_syntax": 5,
            "required_tags": 3,
        }
    },
    "content_quality": {
        "weight": 20,  # Maintain high weight
        "description": "Real, substantial, and engaging content",
        "breakdown": {
            "text_length": 8,
            "section_count": 6,
            "content_depth": 6,
        }
    },
    "marketing_quality": {
        "weight": 12,  # New! Marketing quality
        "description": "Marketing effectiveness and persuasion",
        "breakdown": {
            "cta_quality": 5,        # Call-to-action buttons
            "value_props": 4,        # Value propositions
            "social_proof": 3,       # Social proof
        }
    },
    "responsive_design": {
        "weight": 10,  # New! Responsive design depth
        "description": "Responsive design implementation",
        "breakdown": {
            "breakpoint_usage": 5,    # sm, md, lg usage
            "mobile_first": 3,        # Mobile-first strategy
            "flex_grid": 2,           # Flex/Grid responsiveness
        }
    },
    "seo_optimization": {
        "weight": 10,  # New! SEO optimization
        "description": "Search engine optimization",
        "breakdown": {
            "meta_tags": 4,          # title, description
            "heading_structure": 3,   # H1-H6 structure
            "content_keywords": 3,    # Keyword usage
        }
    },
    "accessibility": {
        "weight": 5,  # New! Accessibility
        "description": "Accessibility compliance",
        "breakdown": {
            "image_alts": 2,
            "aria_usage": 2,
            "color_contrast": 1,
        }
    }
}


# ============================================================================
# GRADE THRESHOLDS
# ============================================================================

GRADE_THRESHOLDS = {
    "A+": 95,   # Outstanding
    "A": 90,    # Excellent
    "A-": 85,   # Very Good
    "B+": 80,   # Good
    "B": 75,    # Above Average
    "B-": 70,   # Average (Passing)
    "C+": 65,   # Below Average
    "C": 60,    # Marginal
    "D": 50,    # Poor
    "F": 0,     # Failing
}

PASSING_SCORE = 70

# ============================================================================
# QUALITY THRESHOLDS
# ============================================================================

THRESHOLDS = {
    "content": {
        "outstanding": 2000,  # chars - more levels
        "excellent": 1500,
        "very_good": 1200,
        "good": 800,
        "fair": 500,
        "minimal": 250,
    },
    "sections": {
        "outstanding": 5,     # More granular
        "excellent": 4,
        "good": 3,
        "fair": 2,
    },
    "css_classes": {
        "outstanding": 100,    # Raised standards
        "excellent": 70,
        "very_good": 50,
        "good": 35,
        "fair": 20,
        "minimal": 10,
    },
    "responsive_breakpoints": {
        "excellent": 25,     # Requires rich responsive design
        "good": 15,
        "fair": 10,
        "minimal": 5,
    },
    "semantic_html": {
        "excellent": ["header", "main", "nav", "footer"],  # Must include all
        "good": ["header", "main", "footer"],              # At least 3 key tags
        "fair": ["footer"],                                # Most basic
    },
    "file_size": {
        "min": 1000,       # 1KB
        "max": 500000,     # 500KB
        "small_warning": 2000,
        "large_warning": 200000,
    }
}


# ============================================================================
# SCORING FUNCTIONS
# ============================================================================

def calculate_file_integrity_score(validation_data: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    """
    Calculate file integrity score (5 points max)
    
    Breakdown:
    - File exists: 3 pts
    - Valid size: 2 pts
    """
    score = 0
    breakdown = {}
    
    if validation_data.get("file_exists", False):
        score += 3
        breakdown["file_exists"] = 3
    
    file_size = validation_data.get("file_size", 0)
    if THRESHOLDS["file_size"]["min"] <= file_size <= THRESHOLDS["file_size"]["max"]:
        score += 2
        breakdown["valid_size"] = 2
    elif file_size > 0:
        score += 1
        breakdown["valid_size"] = 1
    
    return score, breakdown


def calculate_placeholder_score(validation_data: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
    """
    Calculate placeholder replacement score (15 points max)
    
    Breakdown:
    - All replaced: 15 pts
    - 50%+ replaced: 7.5 pts
    """
    score = 0
    breakdown = {}
    
    if validation_data.get("placeholders_replaced", False):
        score = 15
        breakdown["no_placeholders"] = 15
    else:
        # Check unreplaced count
        unreplaced = validation_data.get("unreplaced_placeholders", [])
        if len(unreplaced) > 0:
            # Estimate original placeholder count (assuming typical template has ~15)
            estimated_total = len(unreplaced) * 2
            replaced_ratio = 1 - (len(unreplaced) / estimated_total)
            if replaced_ratio >= 0.5:
                score = 7.5
                breakdown["partial_replacement"] = 7.5
    
    return int(score), breakdown


def calculate_template_structure_score(validation_data: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
    """
    Calculate template structure match score (25 points max)
    
    Breakdown based on match percentage:
    - 100%: 25 pts
    - 75%+: 18.75 pts
    - 50%+: 12.5 pts
    - 25%+: 6.25 pts
    """
    score = 0
    breakdown = {}
    
    match_score = validation_data.get("template_match_score", 0)
    
    if match_score >= 1.0:
        score = 25
        breakdown["perfect_match"] = 25
    elif match_score >= 0.75:
        score = 18.75
        breakdown["good_match"] = 18.75
    elif match_score >= 0.50:
        score = 12.5
        breakdown["fair_match"] = 12.5
    elif match_score >= 0.25:
        score = 6.25
        breakdown["poor_match"] = 6.25
    
    return score, breakdown


def calculate_html_quality_score(validation_data: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
    """
    Calculate HTML quality score (15 points max) - Fine-grained scoring
    
    Breakdown:
    - Valid syntax: 6 pts (subdivided by error count)
    - Required tags: 5 pts
    - Semantic tags: 4 pts (linear scoring)
    """
    score = 0
    breakdown = {}
    
    # Valid syntax (6 pts) - decreases by error count
    if validation_data.get("html_structure_valid", False):
        syntax_score = 6.0
    else:
        errors = validation_data.get("syntax_errors", [])
        error_count = len(errors)
        
        if error_count == 0:
            syntax_score = 6.0
        elif error_count == 1:
            syntax_score = 5.5  # 1 error
        elif error_count == 2:
            syntax_score = 5.0  # 2 errors
        elif error_count == 3:
            syntax_score = 4.5  # 3 errors (reduced penalty)
        elif error_count == 4:
            syntax_score = 4.0  # 4 errors
        elif error_count == 5:
            syntax_score = 3.5  # 5 errors
        elif error_count <= 7:
            syntax_score = 3.0  # 6-7 errors
        elif error_count <= 10:
            syntax_score = 2.0  # 8-10 errors
        else:
            syntax_score = 1.0  # >10 errors
    
    score += syntax_score
    breakdown["valid_syntax"] = syntax_score
    
    # Required tags (5 pts)
    if validation_data.get("has_required_tags", False):
        score += 5
        breakdown["required_tags"] = 5
    
    # Semantic tags (4 pts) - linear scoring
    details = validation_data.get("details", {})
    structure = details.get("structure_validation", {})
    semantic_count = structure.get("semantic_tags_count", 0)
    
    # More granular semantic tag scoring
    if semantic_count >= 6:
        semantic_score = 4.0  # 6+ semantic tags
    elif semantic_count == 5:
        semantic_score = 3.8  # 5 tags
    elif semantic_count == 4:
        semantic_score = 3.5  # 4 tags
    elif semantic_count == 3:
        semantic_score = 3.0  # 3 tags
    elif semantic_count == 2:
        semantic_score = 2.0  # 2 tags
    elif semantic_count == 1:
        semantic_score = 1.0  # 1 tag
    else:
        semantic_score = 0
    
    score += semantic_score
    breakdown["semantic_tags"] = semantic_score
    
    return score, breakdown


def calculate_content_quality_score(validation_data: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
    """
    Calculate content quality score (30 points max) - Highly fine-grained scoring
    
    Breakdown:
    - Text length: 12 pts (ultra fine-grained linear scoring, every 100 chars makes a difference)
    - Section count: 8 pts (every section has value)
    - Content depth: 10 pts (combines multiple factors, more detailed)
    """
    score = 0
    breakdown = {}
    
    details = validation_data.get("details", {})
    content = details.get("content_quality", {})
    
    # Text length (12 pts) - ultra fine-grained scoring using smoother curve
    text_length = content.get("total_text_length", 0)
    if text_length >= THRESHOLDS["content"]["outstanding"]:
        text_score = 12.0
    elif text_length >= THRESHOLDS["content"]["excellent"]:
        # Linear interpolation: 1500-2000 → 11.0-12.0
        ratio = (text_length - THRESHOLDS["content"]["excellent"]) / (THRESHOLDS["content"]["outstanding"] - THRESHOLDS["content"]["excellent"])
        text_score = 11.0 + ratio * 1.0
    elif text_length >= THRESHOLDS["content"]["very_good"]:
        # Linear interpolation: 1200-1500 → 10.0-11.0
        ratio = (text_length - THRESHOLDS["content"]["very_good"]) / (THRESHOLDS["content"]["excellent"] - THRESHOLDS["content"]["very_good"])
        text_score = 10.0 + ratio * 1.0
    elif text_length >= THRESHOLDS["content"]["good"]:
        # Linear interpolation: 800-1200 → 8.0-10.0 (increased slope)
        ratio = (text_length - THRESHOLDS["content"]["good"]) / (THRESHOLDS["content"]["very_good"] - THRESHOLDS["content"]["good"])
        text_score = 8.0 + ratio * 2.0
    elif text_length >= THRESHOLDS["content"]["fair"]:
        # Linear interpolation: 500-800 → 5.0-8.0 (increased slope)
        ratio = (text_length - THRESHOLDS["content"]["fair"]) / (THRESHOLDS["content"]["good"] - THRESHOLDS["content"]["fair"])
        text_score = 5.0 + ratio * 3.0
    elif text_length >= THRESHOLDS["content"]["minimal"]:
        # Linear interpolation: 250-500 → 2.0-5.0
        ratio = (text_length - THRESHOLDS["content"]["minimal"]) / (THRESHOLDS["content"]["fair"] - THRESHOLDS["content"]["minimal"])
        text_score = 2.0 + ratio * 3.0
    else:
        # <250 chars: score proportionally
        text_score = (text_length / THRESHOLDS["content"]["minimal"]) * 2.0
    
    score += text_score
    breakdown["text_length"] = round(text_score, 2)
    
    # Section count (8 pts) - each section is more valuable
    section_count = content.get("section_count", 0)
    if section_count >= THRESHOLDS["sections"]["outstanding"]:
        section_score = 8.0
    elif section_count >= THRESHOLDS["sections"]["excellent"]:
        section_score = 7.5
    elif section_count >= THRESHOLDS["sections"]["good"]:
        section_score = 6.0  # 3 sections (most common)
    elif section_count >= THRESHOLDS["sections"]["fair"]:
        section_score = 4.0
    elif section_count >= 1:
        section_score = 2.0
    else:
        section_score = 0
    
    score += section_score
    breakdown["section_count"] = section_score
    
    # Content depth (10 pts) - more comprehensive composite scoring
    depth_score = 0
    
    # 1. Placeholders replaced (2 pts)
    if validation_data.get("placeholders_replaced", False):
        depth_score += 2
        
    # 2. Content richness (4 pts) - based on text length, more granular
    if text_length >= THRESHOLDS["content"]["outstanding"]:
        depth_score += 4.0
    elif text_length >= THRESHOLDS["content"]["excellent"]:
        depth_score += 3.5
    elif text_length >= THRESHOLDS["content"]["very_good"]:
        depth_score += 3.0
    elif text_length >= THRESHOLDS["content"]["good"]:
        depth_score += 2.5
    elif text_length >= THRESHOLDS["content"]["fair"]:
        depth_score += 2.0
    elif text_length >= THRESHOLDS["content"]["minimal"]:
        depth_score += 1.0
    else:
        depth_score += 0.5
    
    # 3. Paragraph variety (2 pts) - based on paragraph count
    if section_count >= 5:
        depth_score += 2.0
    elif section_count >= 4:
        depth_score += 1.8
    elif section_count >= 3:
        depth_score += 1.5
    elif section_count >= 2:
        depth_score += 1.0
    elif section_count >= 1:
        depth_score += 0.5
    
    # 4. Content/paragraph ratio (2 pts) - average length per paragraph
    if section_count > 0:
        avg_length_per_section = text_length / section_count
        if avg_length_per_section >= 500:  # Each section ≥500 chars
            depth_score += 2.0
        elif avg_length_per_section >= 400:
            depth_score += 1.8
        elif avg_length_per_section >= 350:
            depth_score += 1.5
        elif avg_length_per_section >= 300:
            depth_score += 1.2
        elif avg_length_per_section >= 200:
            depth_score += 0.8
        else:
            depth_score += 0.5
    
    score += depth_score
    breakdown["content_depth"] = round(depth_score, 2)
    
    return round(score, 2), breakdown


def calculate_styling_score(validation_data: Dict[str, Any]) -> Tuple[float, Dict[str, Any]]:
    """
    Calculate styling and design score (10 points max) - Fine-grained scoring
    
    Breakdown:
    - CSS classes: 5 pts (fine-grained linear scoring)
    - Responsive: 3 pts (viewport meta tag)
    - Accessibility: 2 pts (image alt tags)
    """
    score = 0
    breakdown = {}
    
    details = validation_data.get("details", {})
    content = details.get("content_quality", {})
    seo = details.get("seo_basics", {})
    
    # CSS classes (5 pts) - fine-grained linear scoring
    css_count = content.get("css_classes_count", 0)
    if css_count >= THRESHOLDS["css_classes"]["outstanding"]:
        css_score = 5.0
    elif css_count >= THRESHOLDS["css_classes"]["excellent"]:
        # Linear interpolation: 60-80 → 4.8-5.0
        ratio = (css_count - THRESHOLDS["css_classes"]["excellent"]) / (THRESHOLDS["css_classes"]["outstanding"] - THRESHOLDS["css_classes"]["excellent"])
        css_score = 4.8 + ratio * 0.2
    elif css_count >= THRESHOLDS["css_classes"]["very_good"]:
        # Linear interpolation: 45-60 → 4.5-4.8
        ratio = (css_count - THRESHOLDS["css_classes"]["very_good"]) / (THRESHOLDS["css_classes"]["excellent"] - THRESHOLDS["css_classes"]["very_good"])
        css_score = 4.5 + ratio * 0.3
    elif css_count >= THRESHOLDS["css_classes"]["good"]:
        # Linear interpolation: 30-45 → 4.0-4.5
        ratio = (css_count - THRESHOLDS["css_classes"]["good"]) / (THRESHOLDS["css_classes"]["very_good"] - THRESHOLDS["css_classes"]["good"])
        css_score = 4.0 + ratio * 0.5
    elif css_count >= THRESHOLDS["css_classes"]["fair"]:
        # Linear interpolation: 15-30 → 3.0-4.0
        ratio = (css_count - THRESHOLDS["css_classes"]["fair"]) / (THRESHOLDS["css_classes"]["good"] - THRESHOLDS["css_classes"]["fair"])
        css_score = 3.0 + ratio * 1.0
    elif css_count >= THRESHOLDS["css_classes"]["minimal"]:
        # Linear interpolation: 5-15 → 1.5-3.0
        ratio = (css_count - THRESHOLDS["css_classes"]["minimal"]) / (THRESHOLDS["css_classes"]["fair"] - THRESHOLDS["css_classes"]["minimal"])
        css_score = 1.5 + ratio * 1.5
    else:
        # <5 classes: score proportionally
        css_score = (css_count / THRESHOLDS["css_classes"]["minimal"]) * 1.5
    
    score += css_score
    breakdown["css_classes"] = round(css_score, 2)
    
    # Responsive (3 pts)
    if seo.get("has_meta_viewport", False):
        score += 3
        breakdown["responsive"] = 3
    
    # Accessibility (2 pts)
    images_total = content.get("images_total", 0)
    images_without_alt = content.get("images_without_alt", 0)
    if images_total > 0:
        if images_without_alt == 0:
            score += 2
            breakdown["accessibility"] = 2
        elif images_without_alt < images_total // 2:
            score += 1
            breakdown["accessibility"] = 1
    else:
        # No images, give full credit
        score += 2
        breakdown["accessibility"] = 2
    
    return round(score, 2), breakdown


# ============================================================================
# MAIN SCORING FUNCTION
# ============================================================================

def calculate_comprehensive_score(validation_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Calculate comprehensive score with detailed breakdown
    
    Args:
        validation_data: Validation results from HTML validator
    
    Returns:
        Dictionary with score, grade, breakdown, and analysis
    """
    total_score = 0
    detailed_breakdown = {}
    
    # Calculate each dimension
    file_score, file_breakdown = calculate_file_integrity_score(validation_data)
    total_score += file_score
    detailed_breakdown["file_integrity"] = {
        "score": file_score,
        "max": 5,
        "breakdown": file_breakdown
    }
    
    placeholder_score, placeholder_breakdown = calculate_placeholder_score(validation_data)
    total_score += placeholder_score
    detailed_breakdown["placeholder_replacement"] = {
        "score": placeholder_score,
        "max": 15,
        "breakdown": placeholder_breakdown
    }
    
    structure_score, structure_breakdown = calculate_template_structure_score(validation_data)
    total_score += structure_score
    detailed_breakdown["template_structure"] = {
        "score": structure_score,
        "max": 30,
        "breakdown": structure_breakdown
    }
    
    html_score, html_breakdown = calculate_html_quality_score(validation_data)
    total_score += html_score
    detailed_breakdown["html_quality"] = {
        "score": html_score,
        "max": 20,
        "breakdown": html_breakdown
    }
    
    content_score, content_breakdown = calculate_content_quality_score(validation_data)
    total_score += content_score
    detailed_breakdown["content_quality"] = {
        "score": content_score,
        "max": 20,
        "breakdown": content_breakdown
    }
    
    styling_score, styling_breakdown = calculate_styling_score(validation_data)
    total_score += styling_score
    detailed_breakdown["styling_design"] = {
        "score": styling_score,
        "max": 10,
        "breakdown": styling_breakdown
    }
    
    # Determine grade
    grade = "F"
    for grade_name, threshold in sorted(GRADE_THRESHOLDS.items(), key=lambda x: x[1], reverse=True):
        if total_score >= threshold:
            grade = grade_name
            break
    
    # Determine pass/fail
    passed = total_score >= PASSING_SCORE
    
    # Generate performance analysis
    performance_level = "Excellent" if total_score >= 90 else \
                       "Good" if total_score >= 80 else \
                       "Fair" if total_score >= 70 else \
                       "Poor" if total_score >= 50 else "Failed"
    
    return {
        "total_score": total_score,
        "max_score": 100,
        "grade": grade,
        "passed": passed,
        "performance_level": performance_level,
        "breakdown": detailed_breakdown,
        "summary": {
            "strengths": _identify_strengths(detailed_breakdown),
            "weaknesses": _identify_weaknesses(detailed_breakdown),
            "improvement_suggestions": _generate_suggestions(detailed_breakdown, validation_data)
        }
    }


def _identify_strengths(breakdown: Dict[str, Any]) -> list:
    """Identify scoring strengths"""
    strengths = []
    
    for category, data in breakdown.items():
        if data["score"] >= data["max"] * 0.8:  # 80%+ is a strength
            strengths.append(f"{category}: {data['score']}/{data['max']}")
    
    return strengths


def _identify_weaknesses(breakdown: Dict[str, Any]) -> list:
    """Identify scoring weaknesses"""
    weaknesses = []
    
    for category, data in breakdown.items():
        if data["score"] < data["max"] * 0.5:  # <50% is a weakness
            weaknesses.append(f"{category}: {data['score']}/{data['max']}")
    
    return weaknesses


def _generate_suggestions(breakdown: Dict[str, Any], validation_data: Dict[str, Any]) -> list:
    """Generate improvement suggestions"""
    suggestions = []
    
    # Check each category
    if breakdown["placeholder_replacement"]["score"] < 15:
        suggestions.append("Replace all template placeholders with real content")
    
    if breakdown["template_structure"]["score"] < 20:
        suggestions.append("Ensure all required template sections are present")
    
    if breakdown["html_quality"]["score"] < 15:
        suggestions.append("Fix HTML syntax errors and use semantic tags")
    
    if breakdown["content_quality"]["score"] < 15:
        suggestions.append("Add more substantial content (aim for 500+ characters)")
    
    if breakdown["styling_design"]["score"] < 7:
        suggestions.append("Improve styling with more CSS classes and responsive design")
    
    # SEO suggestions
    details = validation_data.get("details", {})
    seo = details.get("seo_basics", {})
    if not seo.get("has_meta_description", False):
        suggestions.append("Add meta description for better SEO")
    
    return suggestions


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def print_score_report(scoring_result: Dict[str, Any]):
    """Print a formatted score report"""
    print("\n" + "="*70)
    print("LANDING PAGE QUALITY SCORE REPORT")
    print("="*70)
    
    print(f"\n📊 Overall Score: {scoring_result['total_score']}/100")
    print(f"🎓 Grade: {scoring_result['grade']}")
    print(f"✅ Status: {'PASSED' if scoring_result['passed'] else 'FAILED'}")
    print(f"📈 Performance Level: {scoring_result['performance_level']}")
    
    print("\n" + "-"*70)
    print("DETAILED BREAKDOWN")
    print("-"*70)
    
    for category, data in scoring_result['breakdown'].items():
        percentage = (data['score'] / data['max']) * 100 if data['max'] > 0 else 0
        print(f"\n{category.replace('_', ' ').title()}: {data['score']}/{data['max']} ({percentage:.0f}%)")
        for item, value in data['breakdown'].items():
            print(f"  • {item.replace('_', ' ').title()}: {value} pts")
    
    if scoring_result['summary']['strengths']:
        print("\n" + "-"*70)
        print("💪 STRENGTHS")
        print("-"*70)
        for strength in scoring_result['summary']['strengths']:
            print(f"  ✓ {strength}")
    
    if scoring_result['summary']['weaknesses']:
        print("\n" + "-"*70)
        print("⚠️  WEAKNESSES")
        print("-"*70)
        for weakness in scoring_result['summary']['weaknesses']:
            print(f"  ✗ {weakness}")
    
    if scoring_result['summary']['improvement_suggestions']:
        print("\n" + "-"*70)
        print("💡 IMPROVEMENT SUGGESTIONS")
        print("-"*70)
        for suggestion in scoring_result['summary']['improvement_suggestions']:
            print(f"  → {suggestion}")
    
    print("\n" + "="*70 + "\n")


if __name__ == "__main__":
    # Example usage
    sample_validation = {
        "file_exists": True,
        "file_size": 5435,
        "placeholders_replaced": True,
        "unreplaced_placeholders": [],
        "html_structure_valid": False,
        "has_required_tags": True,
        "syntax_errors": ["Minor error"],
        "template_match_score": 1.0,
        "details": {
            "content_quality": {
                "total_text_length": 1008,
                "section_count": 3,
                "css_classes_count": 57,
                "images_total": 0,
                "images_without_alt": 0,
            },
            "seo_basics": {
                "has_meta_viewport": True,
                "has_meta_description": False,
            },
            "structure_validation": {
                "semantic_tags_count": 4,
            }
        }
    }
    
    result = calculate_comprehensive_score(sample_validation)
    print_score_report(result)
