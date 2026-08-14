"""
Core analysis functions for book writing tools.
These functions perform the actual work and can be called directly or via MCP tools.
"""

import re
from pathlib import Path


def get_text_content(text: str = None, file_path: str = None) -> str:
    """Get text content from either direct text or file path.
    
    Args:
        text: Direct text content
        file_path: Path to file to read
        
    Returns:
        Text content or error message
    """
    if file_path:
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            return f"Error reading file: {str(e)}"
    elif text:
        return text
    else:
        return ""


def analyze_word_count(content: str) -> dict:
    """Analyze word count statistics.
    
    Args:
        content: Text content to analyze
        
    Returns:
        Dictionary with word count statistics
    """
    if not content or not content.strip():
        return {"error": "Content is empty"}
    
    words = content.split()
    word_count = len(words)
    char_count = len(content)
    
    # Estimate reading time (average 200 words per minute)
    reading_time = round(word_count / 200, 1)
    
    return {
        "word_count": word_count,
        "char_count": char_count,
        "reading_time": reading_time
    }


def analyze_chapter_content(content: str, target_words: int = 1000) -> dict:
    """Analyze chapter quality metrics.
    
    Args:
        content: Chapter content
        target_words: Target word count
        
    Returns:
        Dictionary with quality metrics
    """
    if not content or not content.strip():
        return {"error": "Content is empty"}
    
    words = content.split()
    word_count = len(words)
    percentage = round((word_count / target_words) * 100, 1)
    
    section_count = len(re.findall(r"^#+\s+", content, re.MULTILINE))
    paragraphs = [p.strip() for p in content.split("\n\n") if p.strip()]
    paragraph_count = len(paragraphs)
    avg_para_length = round(word_count / paragraph_count, 1) if paragraph_count > 0 else 0
    has_examples = bool(re.search(r"```|^\s*-\s+", content, re.MULTILINE))
    
    return {
        "word_count": word_count,
        "target_words": target_words,
        "percentage": percentage,
        "meets_target": word_count >= target_words * 0.9,
        "section_count": section_count,
        "paragraph_count": paragraph_count,
        "avg_para_length": avg_para_length,
        "has_examples": has_examples
    }


def extract_text_keywords(content: str, top_n: int = 10) -> list:
    """Extract top keywords from text.
    
    Args:
        content: Text content
        top_n: Number of top keywords to return
        
    Returns:
        List of (keyword, frequency) tuples
    """
    if not content or not content.strip():
        return []
    
    # Common stop words
    stop_words = {
        "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
        "of", "with", "by", "from", "as", "is", "was", "are", "were", "be",
        "been", "being", "have", "has", "had", "do", "does", "did", "will",
        "would", "should", "could", "may", "might", "must", "can", "this",
        "that", "these", "those", "i", "you", "he", "she", "it", "we", "they"
    }
    
    words = re.findall(r"\b[a-z]{3,}\b", content.lower())
    word_freq = {}
    for word in words:
        if word not in stop_words:
            word_freq[word] = word_freq.get(word, 0) + 1
    
    return sorted(word_freq.items(), key=lambda x: x[1], reverse=True)[:top_n]


def validate_markdown_format(content: str) -> dict:
    """Validate markdown structure.
    
    Args:
        content: Markdown content
        
    Returns:
        Dictionary with validation results
    """
    if not content or not content.strip():
        return {"error": "Content is empty"}
    
    issues = []
    
    # Check for headers
    headers = re.findall(r"^(#+)\s+(.+)$", content, re.MULTILINE)
    if not headers:
        issues.append("No headers found")
    else:
        # Check header hierarchy
        prev_level = 0
        for i, (hashes, title) in enumerate(headers, 1):
            level = len(hashes)
            if level > prev_level + 1 and prev_level > 0:
                issues.append(f"Header {i} skips level (from H{prev_level} to H{level})")
            prev_level = level
    
    # Check for duplicate headers
    header_titles = [title.strip() for _, title in headers]
    duplicates = [title for title in header_titles if header_titles.count(title) > 1]
    if duplicates:
        issues.append(f"Duplicate headers found: {', '.join(set(duplicates))}")
    
    # Check for balanced code blocks
    code_blocks = re.findall(r"```", content)
    if len(code_blocks) % 2 != 0:
        issues.append("Unbalanced code block markers")
    
    return {
        "valid": len(issues) == 0,
        "header_count": len(headers),
        "issues": issues
    }
