"""
Shared validation constants and scoring criteria.
Used by HTML validator and other quality assurance tools.

SCORING STRATEGY (Total: 100 points):
1. File exists (5 pts) - Basic requirement
2. No placeholders (15 pts) - No {{...}} variables remaining
3. Template structure match (30 pts) - MOST IMPORTANT: Follows template sections
   - Product template: needs Product Hero + Key Features + Pricing sections
   - Hero template: needs Hero + Features + CTA sections
   - Partial credit based on match percentage
4. HTML structure valid (20 pts) - Valid syntax, proper tags
5. Content quality (20 pts) - Real, substantial content (≥500 chars)
6. Has styling (10 pts) - TailwindCSS classes present

Passing score: 70/100 (Grade C)
"""

# Validation scoring weights
VALIDATION_WEIGHTS = {
    "file_exists": 5,
    "no_placeholders_remaining": 15,  # Check no {{...}} left in final HTML
    "template_structure_match": 30,  # Check if follows template sections (MOST IMPORTANT)
    "html_structure_valid": 20,  # Valid HTML syntax
    "content_quality": 20,  # Real content, not empty or generic
    "has_styling": 10,  # TailwindCSS classes present
}

# Grade thresholds
GRADE_THRESHOLDS = {
    "A": 90,
    "B": 80,
    "C": 70,
    "D": 60,
    "F": 0,
}

# Passing score
PASSING_SCORE = 70

# File size limits (in bytes)
MIN_FILE_SIZE = 1000  # 1KB
MAX_FILE_SIZE = 500000  # 500KB
WARN_FILE_SIZE_SMALL = 2000  # 2KB
WARN_FILE_SIZE_LARGE = 200000  # 200KB

# Required HTML tags
REQUIRED_HTML_TAGS = ["html", "head", "body", "title"]

# Recommended HTML5 semantic tags
RECOMMENDED_SEMANTIC_TAGS = ["header", "main", "section", "footer", "nav", "article"]

# Content quality thresholds
MIN_CONTENT_LENGTH = 500  # characters
MIN_SECTION_COUNT = 1
MIN_CSS_CLASSES = 5
