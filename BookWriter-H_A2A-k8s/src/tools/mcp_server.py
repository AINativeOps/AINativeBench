"""
MCP Server for write_a_book_with_flows tools.

This server exposes all tool functions via the Model Control Protocol (MCP)
using Server-Sent Events (SSE) for real-time communication.
"""

import argparse
import os
import re
import socket
from pathlib import Path
from typing import Any

import requests
import uvicorn
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from starlette.applications import Starlette
from starlette.responses import RedirectResponse
from starlette.routing import Mount, Route

# Load environment variables
load_dotenv()

# Import core analysis functions
from .tool_functions import (
    get_text_content,
    analyze_word_count,
    analyze_chapter_content,
    extract_text_keywords,
    validate_markdown_format,
)

# Initialize FastMCP server with specific configuration for tool exposure
mcp = FastMCP(
    name="write-a-book-tools-server", json_response=False, stateless_http=False
)


# ========================================
# Core Analysis Functions (used by tools)
# ========================================


def _get_text_content(text: str = None, file_path: str = None) -> str:
    """Get text content from either direct text or file path.
    
    Args:
        text: Direct text content
        file_path: Path to file to read
        
    Returns:
        Text content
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
    """Core function to analyze word count statistics.
    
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
    """Core function to analyze chapter quality.
    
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
    """Core function to extract keywords.
    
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
    """Core function to validate markdown structure.
    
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


# ========================================
# Web Search Tools
# ========================================


@mcp.tool()
async def bocha_websearch_tool(query: str, count: int = 3) -> str:
    """
    Uses the Bocha Web Search API for comprehensive web searches.
    This tool provides research capabilities for book writing agents.

    Args:
        query: The search query string
        count: Number of search results to return (default: 3)

    Returns:
        Formatted search results with title, URL, summary, and metadata
    """
    url = "https://api.bochaai.com/v1/web-search"
    api_key = os.environ.get("BOCHA_API_KEY", "sk-******")

    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    data = {"query": query, "freshness": "noLimit", "summary": True, "count": count}

    try:
        response = requests.post(url, headers=headers, json=data)

        if response.status_code == 200:
            json_response = response.json()

            if json_response["code"] != 200 or not json_response["data"]:
                return f"Search API request failed, reason: {json_response.get('msg', 'Unknown error')}"

            webpages = json_response["data"]["webPages"]["value"]
            if not webpages:
                return "No relevant results found for the search query."

            formatted_results = ""
            for idx, page in enumerate(webpages, start=1):
                formatted_results += (
                    f"Reference: {idx}\n"
                    f"Title: {page['name']}\n"
                    f"URL: {page['url']}\n"
                    f"Summary: {page['summary']}\n"
                    f"Site Name: {page['siteName']}\n"
                    f"Publish Date: {page['dateLastCrawled']}\n\n"
                )
            return formatted_results.strip()
        else:
            return f"Search API request failed, status code: {response.status_code}"
    except Exception as e:
        return f"Search API error: {str(e)}"


# ========================================
# Text Analysis Tools
# ========================================


@mcp.tool()
async def count_words(text: str = None, file_path: str = None) -> str:
    """
    Counts the number of words in the given text or file.
    
    IMPORTANT: Prefer using file_path parameter for large texts to avoid truncation.

    Args:
        text: The text to analyze (optional if file_path is provided)
        file_path: Path to file to analyze (optional if text is provided)

    Returns:
        Word count statistics
    """
    content = _get_text_content(text, file_path)
    if not content:
        return "Error: No text or file_path provided"
    
    result = analyze_word_count(content)
    if "error" in result:
        return f"Error: {result['error']}"
    
    return (
        f"Word count: {result['word_count']}\n"
        f"Character count: {result['char_count']}\n"
        f"Estimated reading time: {result['reading_time']} minutes"
    )


@mcp.tool()
async def extract_keywords(text: str = None, file_path: str = None, top_n: int = 10) -> str:
    """
    Extracts the most frequent keywords from text (excluding common stop words).
    
    IMPORTANT: Prefer using file_path parameter for large texts to avoid truncation.

    Args:
        text: The text to analyze (optional if file_path is provided)
        file_path: Path to file to analyze (optional if text is provided)
        top_n: Number of top keywords to return (default: 10)

    Returns:
        List of top keywords with their frequencies
    """
    content = _get_text_content(text, file_path)
    if not content:
        return "Error: No text or file_path provided"
    
    keywords = extract_text_keywords(content, top_n)
    if not keywords:
        return "No keywords found"
    
    result = f"Top {top_n} Keywords:\n"
    for i, (keyword, freq) in enumerate(keywords, 1):
        result += f"{i}. {keyword}: {freq} occurrences\n"
    
    return result.strip()


@mcp.tool()
async def analyze_chapter_quality(text: str = None, file_path: str = None, target_words: int = 1000) -> str:
    """
    Analyzes chapter quality and structure metrics.
    
    IMPORTANT: Prefer using file_path parameter for large texts to avoid truncation.
    
    Args:
        text: The chapter text to analyze (optional if file_path is provided)
        file_path: Path to chapter file to analyze (optional if text is provided)
        target_words: Target word count for the chapter (default: 1000)
        
    Returns:
        Chapter quality analysis with structure metrics
    """
    content = _get_text_content(text, file_path)
    if not content:
        return "Error: No text or file_path provided"
    
    result = analyze_chapter_content(content, target_words)
    if "error" in result:
        return f"Error: {result['error']}"
    
    length_status = "✓" if result['meets_target'] else "✗"
    
    return (
        f"Chapter Quality Analysis:\n"
        f"{length_status} Word count: {result['word_count']} / {result['target_words']} ({result['percentage']}%)\n"
        f"  Sections: {result['section_count']}\n"
        f"  Paragraphs: {result['paragraph_count']}\n"
        f"  Avg paragraph length: {result['avg_para_length']} words\n"
        f"  Contains examples/lists: {'Yes' if result['has_examples'] else 'No'}\n"
        f"\nStatus: {'Meets requirements' if result['meets_target'] else 'Below target'}"
    )


# ========================================
# Markdown Tools
# ========================================


@mcp.tool()
async def validate_markdown_structure(markdown_text: str) -> str:
    """
    Validates markdown structure and reports any issues.

    Args:
        markdown_text: The markdown text to validate

    Returns:
        Validation report with any issues found
    """
    issues = []

    if not markdown_text or not markdown_text.strip():
        return "Error: Markdown content is empty"

    # Check for proper header hierarchy
    headers = re.findall(r"^(#{1,6})\s+(.+)$", markdown_text, re.MULTILINE)
    if not headers:
        issues.append("⚠ No headers found")
    else:
        # Check if starts with H1
        if headers[0][0] != "#":
            issues.append("⚠ Document should start with H1 (#)")

        # Check for header level skipping
        prev_level = 0
        for header, _ in headers:
            level = len(header)
            if level > prev_level + 1 and prev_level > 0:
                issues.append(
                    f"⚠ Header level skip detected (from H{prev_level} to H{level})"
                )
            prev_level = level

    # Check for orphaned links
    orphaned_links = re.findall(r"\[([^\]]+)\]\(\)", markdown_text)
    if orphaned_links:
        issues.append(f"⚠ {len(orphaned_links)} orphaned link(s) found (empty URLs)")

    # Check for unbalanced emphasis markers
    if markdown_text.count("**") % 2 != 0:
        issues.append("⚠ Unbalanced bold markers (**)")
    if markdown_text.count("_") % 2 != 0:
        issues.append("⚠ Unbalanced italic markers (_)")

    # Check for very long lines (potential formatting issues)
    lines = markdown_text.split("\n")
    long_lines = [
        i + 1
        for i, line in enumerate(lines)
        if len(line) > 200 and not line.startswith("#")
    ]
    if long_lines:
        issues.append(
            f"ℹ {len(long_lines)} very long line(s) detected (may need formatting)"
        )

    if not issues:
        return "✓ Markdown structure is valid"
    else:
        return "Markdown Validation Report:\n" + "\n".join(issues)


# ========================================
# Book-Level Analysis Tools (for Reviewer)
# ========================================


@mcp.tool()
async def count_book_words(file_path: str) -> str:
    """
    Counts words in a complete book file.
    Designed for book_reviewer to analyze the entire book.
    
    Args:
        file_path: Path to the book markdown file
        
    Returns:
        Word count statistics for the entire book
    """
    content = get_text_content(file_path=file_path)
    if not content or content.startswith("Error"):
        return f"Error: {content}" if content.startswith("Error") else "Error: Could not read file"
    
    result = analyze_word_count(content)
    if "error" in result:
        return f"Error: {result['error']}"
    
    return (
        f"Word count: {result['word_count']}\n"
        f"Character count: {result['char_count']}\n"
        f"Estimated reading time: {result['reading_time']} minutes"
    )


@mcp.tool()
async def analyze_book_quality(file_path: str, target_words: int = 4000) -> str:
    """
    Analyzes the quality of a complete book file.
    Designed for book_reviewer to assess the entire book.
    
    Args:
        file_path: Path to the book markdown file
        target_words: Target word count for the entire book (default: 4000)
        
    Returns:
        Comprehensive quality analysis of the book
    """
    content = get_text_content(file_path=file_path)
    if not content or content.startswith("Error"):
        return f"Error: {content}" if content.startswith("Error") else "Error: Could not read file"
    
    result = analyze_chapter_content(content, target_words)
    if "error" in result:
        return f"Error: {result['error']}"
    
    length_status = "✓" if result['meets_target'] else "✗"
    
    return (
        f"Book Quality Analysis:\n"
        f"{length_status} Word count: {result['word_count']} / {result['target_words']} ({result['percentage']}%)\n"
        f"  Sections: {result['section_count']}\n"
        f"  Paragraphs: {result['paragraph_count']}\n"
        f"  Avg paragraph length: {result['avg_para_length']} words\n"
        f"  Contains examples/lists: {'Yes' if result['has_examples'] else 'No'}\n"
        f"\nStatus: {'Meets requirements' if result['meets_target'] else 'Below target'}"
    )


@mcp.tool()
async def extract_book_keywords(file_path: str, top_n: int = 10) -> str:
    """
    Extracts keywords from a complete book file.
    Designed for book_reviewer to analyze the entire book.
    
    Args:
        file_path: Path to the book markdown file
        top_n: Number of top keywords to return (default: 10)
        
    Returns:
        Top keywords from the entire book
    """
    content = get_text_content(file_path=file_path)
    if not content or content.startswith("Error"):
        return f"Error: {content}" if content.startswith("Error") else "Error: Could not read file"
    
    keywords = extract_text_keywords(content, top_n)
    if not keywords:
        return "No keywords found"
    
    result = f"Top {top_n} Keywords:\n"
    for i, (keyword, freq) in enumerate(keywords, 1):
        result += f"{i}. {keyword}: {freq} occurrences\n"
    
    return result.strip()


@mcp.tool()
async def validate_book_markdown(file_path: str) -> str:
    """
    Validates markdown structure of a complete book file.
    Designed for book_reviewer to validate the entire book.
    
    Args:
        file_path: Path to the book markdown file
        
    Returns:
        Validation results for the entire book
    """
    content = get_text_content(file_path=file_path)
    if not content or content.startswith("Error"):
        return f"Error: {content}" if content.startswith("Error") else "Error: Could not read file"
    
    result = validate_markdown_format(content)
    if "error" in result:
        return f"Error: {result['error']}"
    
    if result['valid']:
        return f"✓ Markdown structure is valid\nHeaders found: {result['header_count']}"
    else:
        return (
            f"✗ Markdown validation issues found:\n"
            + "\n".join(f"  - {issue}" for issue in result['issues'])
        )


# ========================================
# Server Setup and Main Function
# ========================================


def find_free_port(start_port: int = 8150, max_attempts: int = 10) -> int:
    """
    Find an available port starting from start_port.

    Args:
        start_port: Port to start searching from
        max_attempts: Maximum number of ports to try

    Returns:
        Available port number

    Raises:
        RuntimeError: If no free port found within max_attempts
    """
    for port in range(start_port, start_port + max_attempts):
        try:
            # Try to bind to the port
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("127.0.0.1", port))
                return port
        except OSError:
            # Port is in use, try next one
            continue

    raise RuntimeError(
        f"Could not find free port in range {start_port}-{start_port + max_attempts - 1}"
    )


def update_env_file(port: int, host: str = "127.0.0.1") -> None:
    """
    Update the MCP_SERVER_URL in .env file.

    Args:
        port: Port number to use
        host: Host address to use
    """
    env_path = Path(".env")
    mcp_url = f"http://{host}:{port}/sse"

    # Read existing .env content
    if env_path.exists():
        with open(env_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    else:
        lines = []

    # Update or add MCP_SERVER_URL
    found = False
    for i, line in enumerate(lines):
        if line.startswith("MCP_SERVER_URL="):
            lines[i] = f"MCP_SERVER_URL={mcp_url}\n"
            found = True
            break

    if not found:
        # Add MCP_SERVER_URL at the end
        if lines and not lines[-1].endswith("\n"):
            lines[-1] += "\n"
        lines.append(f"MCP_SERVER_URL={mcp_url}\n")

    # Write back to .env
    with open(env_path, "w", encoding="utf-8") as f:
        f.writelines(lines)

    print(f"✓ Updated .env: MCP_SERVER_URL={mcp_url}")


def main(argv: list[str] | None = None) -> int:
    """
    Main entry point for starting the MCP server.

    Args:
        argv: Command line arguments (optional)

    Returns:
        Exit code (0 for success)
    """
    parser = argparse.ArgumentParser(
        description="Run MCP server for write_a_book_with_flows tools"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Port to listen on (default: auto-find starting from 8150)",
    )
    parser.add_argument(
        "--host",
        type=str,
        default=os.environ.get("MCP_HOST", os.environ.get("A2A_HOST", "0.0.0.0")),
        help="Host to bind to (default: 127.0.0.1)",
    )
    parser.add_argument(
        "--no-update-env",
        action="store_true",
        help="Do not update .env file with MCP_SERVER_URL",
    )
    args = parser.parse_args(argv)

    # Check MCP_PORT/A2A_PORT env vars first, then auto-detect
    if args.port is None:
        env_port = int(os.environ.get("MCP_PORT", os.environ.get("A2A_PORT", "0")))
        if env_port > 0:
            args.port = env_port
            print(f"📌 Using port from environment: {args.port}")
        else:
            try:
                args.port = find_free_port(start_port=8150)
                print(f"🔍 Auto-detected free port: {args.port}")
            except RuntimeError as e:
                print(f"❌ Error: {e}")
                return 1

    # Update .env file with the MCP server URL (unless disabled)
    if not args.no_update_env:
        try:
            update_env_file(args.port, args.host)
        except Exception as e:
            print(f"⚠️  Warning: Could not update .env file: {e}")
            print(
                "   Server will still start, but you may need to manually set MCP_SERVER_URL"
            )

    # Create the SSE application for MCP communication
    sse_subapp = mcp.sse_app()

    # Set up routing with user-friendly redirects
    app = Starlette(
        routes=[
            Route("/", lambda request: RedirectResponse(url="/sse")),
            Route("/sse/", lambda request: RedirectResponse(url="/sse")),
            Mount("/", app=sse_subapp),
        ]
    )

    print(f"\n{'='*60}")
    print(f"Starting MCP server for write_a_book_with_flows tools...")
    print(f"Server URL: http://{args.host}:{args.port}/sse")
    print(f"{'='*60}")
    print(f"Available tools:")
    print("\nChapter-level tools (for chapter_writer):")
    print("  - bocha_websearch_tool: Web search using Bocha API")
    print("  - count_words: Count words in text")
    print("  - analyze_chapter_quality: Analyze chapter quality")
    print("  - extract_keywords: Extract keywords from text")
    print("  - validate_markdown_structure: Validate markdown")
    print("\nBook-level tools (for book_reviewer):")
    print("  - count_book_words: Count words in book file")
    print("  - analyze_book_quality: Analyze book quality")
    print("  - extract_book_keywords: Extract keywords from book file")
    print("  - validate_book_markdown: Validate book markdown")
    print(f"\nPress Ctrl+C to stop the server.")

    # Start the server
    uvicorn.run(app, host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
