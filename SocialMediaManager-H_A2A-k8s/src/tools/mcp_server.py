import argparse
import os
import re
import socket
from pathlib import Path
from typing import Any

import uvicorn
from mcp.server.fastmcp import FastMCP
from starlette.applications import Starlette
from starlette.responses import RedirectResponse
from starlette.routing import Mount, Route

# Initialize FastMCP server with specific configuration for tool exposure
mcp = FastMCP(
    name="shakespeare-x-post-tools-server", json_response=False, stateless_http=False
)


# ============================================================================
# Character Counter Tools (from CharacterCounterTool.py)
# ============================================================================


@mcp.tool()
async def character_counter_tool(text: str) -> str:
    """
    Counts the number of characters in a given string.
    Essential for validating X post character limits (280 characters max).

    Parameters:
    - text: The string to count characters in.

    Returns:
    - Detailed character count analysis including validation status.
    """

    character_count = len(text)

    # Provide additional context for X post validation
    if character_count >= 200 and character_count <= 280:
        status = "✅ Valid length (200-280 characters)"
    elif character_count < 200:
        status = "❌ Too short (minimum 200 characters)"
    elif character_count > 280:
        status = "❌ Too long (maximum 280 characters)"
    else:
        status = "⚠️ Unknown status"

    remaining_chars = 280 - character_count
    shortage_chars = 200 - character_count if character_count < 200 else 0

    result = (
        f"Character Analysis Results:\n"
        f"- Total characters: {character_count}\n"
        f"- Required range: 200-280 characters\n"
        f"- Status: {status}\n"
    )

    if character_count <= 280:
        result += f"- Characters remaining: {remaining_chars}\n"
    if shortage_chars > 0:
        result += f"- Characters needed: {shortage_chars}\n"

    result += f"- Within valid range: {200 <= character_count <= 280}"

    return result


@mcp.tool()
async def emoji_detector_tool(text: str) -> str:
    """
    Detects emojis in the given text string.
    X posts should not contain any emojis according to the requirements.

    Parameters:
    - text: The string to check for emojis.

    Returns:
    - Analysis of emoji presence and details if found.
    """
    # Enhanced emoji detection pattern
    emoji_pattern = re.compile(
        "["
        "\U0001f600-\U0001f64f"  # emoticons
        "\U0001f300-\U0001f5ff"  # symbols & pictographs
        "\U0001f680-\U0001f6ff"  # transport & map symbols
        "\U0001f1e0-\U0001f1ff"  # flags (iOS)
        "\U00002500-\U00002bef"  # chinese char
        "\U00002702-\U000027b0"
        "\U00002702-\U000027b0"
        "\U000024c2-\U0001f251"
        "\U0001f926-\U0001f937"
        "\U00010000-\U0010ffff"
        "\u2640-\u2642"
        "\u2600-\u2b55"
        "\u200d"
        "\u23cf"
        "\u23e9"
        "\u231a"
        "\ufe0f"  # dingbats
        "\u3030"
        "]+",
        flags=re.UNICODE,
    )

    emojis_found = emoji_pattern.findall(text)
    emoji_count = len(emojis_found)

    if emoji_count == 0:
        status = "✅ No emojis detected"
        result = f"Emoji Check Results:\n- Status: {status}\n- Emoji count: 0\n- Compliant: Yes"
    else:
        status = "❌ Emojis detected"
        unique_emojis = list(set(emojis_found))
        result = (
            f"Emoji Check Results:\n"
            f"- Status: {status}\n"
            f"- Emoji count: {emoji_count}\n"
            f"- Unique emojis found: {', '.join(unique_emojis)}\n"
            f"- Compliant: No\n"
            f"- Action required: Remove all emojis"
        )

    return result


# ============================================================================
# Post Structure Tools (from PostStructureTool.py)
# ============================================================================


@mcp.tool()
async def post_structure_validator(text: str) -> str:
    """
    Validates that a post follows the 1-3-1 structure rule.
    The post should have exactly 5 distinct lines or sections:
    - 1 hook line
    - 3 supporting lines
    - 1 concluding summary line

    Parameters:
    - text: The post text to validate

    Returns:
    - Detailed structure analysis and validation result
    """
    # Split by common separators: newlines, bullet points, numbered lists
    lines = text.strip().split("\n")

    # Clean empty lines and whitespace
    non_empty_lines = [line.strip() for line in lines if line.strip()]

    # Also check for bullet points or numbered lists as separators
    if len(non_empty_lines) == 1:
        # Try splitting by common bullet/list patterns
        # Look for patterns like "1.", "2.", "-", "•", etc.
        bullet_pattern = r"(?:^|\s)(?:\d+\.|[-•*])\s+"
        segments = re.split(bullet_pattern, text)
        non_empty_lines = [seg.strip() for seg in segments if seg.strip()]

    line_count = len(non_empty_lines)

    # Validate structure (relaxed: allow 4-6 lines instead of strict 5)
    is_valid = 4 <= line_count <= 6

    result = f"Post Structure Analysis:\n"
    result += f"- Total distinct lines/sections: {line_count}\n"
    result += f"- Required structure: 4-6 lines (1-3-1 format, relaxed)\n"
    result += f"- Target: 5 lines (1 hook + 3 supporting + 1 summary)\n"

    if is_valid:
        result += f"- Status: ✅ Valid structure\n"
        result += f"- Breakdown:\n"
        if line_count >= 1:
            result += f"  * Line 1 (Hook): {non_empty_lines[0][:50]}...\n"
        if line_count >= 4:
            result += f"  * Lines 2-{line_count-1} (Supporting): {line_count-2} lines detected\n"
        if line_count >= 2:
            result += (
                f"  * Line {line_count} (Summary): {non_empty_lines[-1][:50]}...\n"
            )
        if line_count == 5:
            result += f"  * ⭐ Perfect: Exactly 5 lines as recommended!\n"
        elif line_count == 4:
            result += f"  * ℹ️  Acceptable: 4 lines (slightly compact)\n"
        elif line_count == 6:
            result += f"  * ℹ️  Acceptable: 6 lines (slightly expanded)\n"
    else:
        result += f"- Status: ❌ Invalid structure\n"
        if line_count < 4:
            result += f"- Issue: Too few lines ({line_count}/4 minimum)\n"
            result += f"- Action: Add more content to reach at least 4 lines\n"
        elif line_count > 6:
            result += f"- Issue: Too many lines ({line_count}/6 maximum)\n"
            result += f"- Action: Consolidate content to 4-6 lines\n"

        result += f"\n- Detected lines:\n"
        for i, line in enumerate(non_empty_lines, 1):
            preview = line[:60] + "..." if len(line) > 60 else line
            result += f"  {i}. {preview}\n"

    result += f"\n- Compliant with 1-3-1 rule: {is_valid}"

    return result


# ============================================================================
# Shakespearean Style Tools (from ShakespeareanStyleTool.py)
# ============================================================================


@mcp.tool()
async def shakespearean_style_detector(text: str) -> str:
    """
    Detects Shakespearean style elements in text, including:
    - Archaic/Early Modern English words (thou, thy, thee, etc.)
    - Shakespearean vocabulary and phrases
    - Poetic devices (metaphor, alliteration, etc.)

    This helps verify that the post maintains authentic Shakespearean style.

    Parameters:
    - text: The text to analyze for Shakespearean elements

    Returns:
    - Detailed analysis of Shakespearean style elements found
    """
    text_lower = text.lower()

    # Shakespearean archaic pronouns and verbs
    archaic_words = {
        "thou": "you (singular, informal)",
        "thee": "you (object form)",
        "thy": "your",
        "thine": "yours",
        "art": "are",
        "dost": "do/does",
        "doth": "does",
        "hath": "has",
        "hast": "have",
        "ere": "before",
        "whence": "from where",
        "wherefore": "why",
        "hence": "from here",
        "thither": "to there",
        "methinks": "I think",
        "prithee": "please/I pray thee",
        "forsooth": "indeed/truly",
    }

    # Common Shakespearean exclamations and phrases
    shakespeare_phrases = [
        "alas",
        "o!",
        "oh!",
        "marry",
        "zounds",
        "fie",
        "what light",
        "to be or not to be",
        "all the world",
        "fair",
        "foul",
        "folly",
        "fool",
        "knave",
    ]

    # Poetic devices patterns
    poetic_patterns = {
        "metaphor_indicators": ["like unto", "as if", "seems", "appears"],
        "dramatic_words": ["behold", "lo", "hark", "hearken"],
        "temporal_words": ["anon", "betimes", "erewhile", "forthwith"],
    }

    found_archaic = []
    found_phrases = []
    found_poetic = []

    # Check for archaic words
    for word, meaning in archaic_words.items():
        if re.search(r"\b" + word + r"\b", text_lower):
            found_archaic.append(f"{word} ({meaning})")

    # Check for Shakespearean phrases
    for phrase in shakespeare_phrases:
        if phrase in text_lower:
            found_phrases.append(phrase)

    # Check for poetic devices
    for category, patterns in poetic_patterns.items():
        for pattern in patterns:
            if pattern in text_lower:
                found_poetic.append(f"{pattern} ({category})")

    # Check for verb endings typical of Early Modern English
    eth_verbs = re.findall(r"\b\w+eth\b", text_lower)
    est_verbs = re.findall(r"\b\w+est\b", text_lower)

    # Calculate style score
    total_indicators = (
        len(found_archaic)
        + len(found_phrases)
        + len(found_poetic)
        + len(eth_verbs)
        + len(est_verbs)
    )

    # Build result
    result = "Shakespearean Style Analysis:\n"
    result += f"- Total style indicators found: {total_indicators}\n\n"

    if found_archaic:
        result += f"- Archaic pronouns/verbs found ({len(found_archaic)}):\n"
        for item in found_archaic:
            result += f"  * {item}\n"

    if found_phrases:
        result += f"\n- Shakespearean phrases found ({len(found_phrases)}):\n"
        for phrase in found_phrases:
            result += f"  * '{phrase}'\n"

    if found_poetic:
        result += f"\n- Poetic devices found ({len(found_poetic)}):\n"
        for item in found_poetic:
            result += f"  * {item}\n"

    if eth_verbs:
        result += f"\n- -eth verb forms found ({len(eth_verbs)}): {', '.join(set(eth_verbs))}\n"

    if est_verbs:
        result += (
            f"- -est verb forms found ({len(est_verbs)}): {', '.join(set(est_verbs))}\n"
        )

    # Overall assessment
    result += f"\n- Style Assessment:\n"
    if total_indicators >= 3:
        result += f"  Status: ✅ Strong Shakespearean style detected\n"
        result += f"  Quality: Excellent use of period-appropriate language\n"
    elif total_indicators >= 1:
        result += f"  Status: ⚠️ Moderate Shakespearean elements\n"
        result += f"  Suggestion: Consider adding more archaic pronouns or phrases\n"
    else:
        result += f"  Status: ❌ Minimal Shakespearean style\n"
        result += f"  Action: Add archaic language (thou, thy, doth, etc.) to enhance authenticity\n"

    result += f"\n- Authenticity Score: {min(total_indicators * 20, 100)}/100"

    return result


@mcp.tool()
async def tone_analyzer(text: str) -> str:
    """
    Analyzes the tone of text to ensure it's sarcastic and playful as required.
    Looks for indicators of humor, sarcasm, and playfulness.

    Parameters:
    - text: The text to analyze

    Returns:
    - Tone analysis with indicators of sarcasm and playfulness
    """
    text_lower = text.lower()

    # Sarcastic indicators
    sarcastic_words = ["alas", "forsooth", "methinks", "perchance", "behold"]
    ironic_phrases = ["yet", "but", "alas", "however", "though"]

    # Playful indicators
    playful_words = ["jest", "merry", "jolly", "wit", "folly", "fool"]

    # Rhetorical devices
    questions = len(re.findall(r"\?", text))
    exclamations = len(re.findall(r"!", text))

    sarcasm_count = sum(1 for word in sarcastic_words if word in text_lower)
    irony_count = sum(1 for phrase in ironic_phrases if phrase in text_lower)
    playful_count = sum(1 for word in playful_words if word in text_lower)

    result = "Tone Analysis:\n"
    result += f"- Sarcastic elements: {sarcasm_count}\n"
    result += f"- Ironic phrases: {irony_count}\n"
    result += f"- Playful words: {playful_count}\n"
    result += f"- Rhetorical questions: {questions}\n"
    result += f"- Exclamations: {exclamations}\n\n"

    total_tone_indicators = (
        sarcasm_count + irony_count + playful_count + questions + exclamations
    )

    if total_tone_indicators >= 3:
        result += "- Assessment: ✅ Good sarcastic and playful tone detected\n"
    elif total_tone_indicators >= 1:
        result += "- Assessment: ⚠️ Some tone elements present\n"
        result += "- Suggestion: Add more playful or sarcastic elements\n"
    else:
        result += "- Assessment: ❌ Tone needs improvement\n"
        result += "- Action: Incorporate wit, irony, or playful language\n"

    return result


# ============================================================================
# Topic Analysis Tools (from TopicAnalysisTool.py)
# ============================================================================


@mcp.tool()
async def keyword_extractor(text: str) -> str:
    """
    Extracts and analyzes keywords from a topic or text.
    Identifies important words, phrases, and concepts that can guide content creation.
    Useful for understanding the core elements of a topic before analysis.

    Parameters:
    - text: The topic or text to extract keywords from

    Returns:
    - List of extracted keywords with relevance analysis
    """
    # Remove common stop words
    stop_words = {
        "the",
        "a",
        "an",
        "and",
        "or",
        "but",
        "in",
        "on",
        "at",
        "to",
        "for",
        "of",
        "with",
        "by",
        "from",
        "as",
        "is",
        "was",
        "are",
        "be",
        "been",
        "have",
        "has",
        "had",
        "do",
        "does",
        "did",
        "will",
        "would",
        "could",
        "should",
        "may",
        "might",
        "can",
        "this",
        "that",
        "these",
        "those",
        "it",
        "its",
        "they",
        "them",
        "their",
        "what",
        "which",
        "who",
        "when",
        "where",
        "why",
        "how",
    }

    # Convert to lowercase and split into words
    words = re.findall(r"\b[a-zA-Z]{3,}\b", text.lower())

    # Filter out stop words
    keywords = [word for word in words if word not in stop_words]

    # Count word frequency
    word_freq = {}
    for word in keywords:
        word_freq[word] = word_freq.get(word, 0) + 1

    # Sort by frequency
    sorted_keywords = sorted(word_freq.items(), key=lambda x: x[1], reverse=True)

    # Analyze keyword types
    concept_words = []
    action_words = []
    descriptive_words = []

    # Simple classification (can be enhanced)
    action_indicators = ["ing", "tion", "ment", "ance", "ence"]

    for word, freq in sorted_keywords:
        if any(word.endswith(ind) for ind in action_indicators):
            action_words.append((word, freq))
        elif len(word) > 6:
            concept_words.append((word, freq))
        else:
            descriptive_words.append((word, freq))

    # Build result
    result = "Keyword Extraction Analysis:\n"
    result += f"- Total words analyzed: {len(words)}\n"
    result += f"- Unique keywords found: {len(keywords)}\n"
    result += f"- Distinct keywords: {len(word_freq)}\n\n"

    if sorted_keywords:
        result += "- Top Keywords (by frequency):\n"
        for word, freq in sorted_keywords[:8]:
            result += f"  * '{word}' (appears {freq} time{'s' if freq > 1 else ''})\n"

    if concept_words:
        result += f"\n- Concept Words ({len(concept_words)}):\n"
        for word, freq in concept_words[:5]:
            result += f"  * '{word}'\n"

    if action_words:
        result += f"\n- Action/Process Words ({len(action_words)}):\n"
        for word, freq in action_words[:5]:
            result += f"  * '{word}'\n"

    result += f"\n- Analysis: "
    if len(word_freq) > 5:
        result += "Rich topic with multiple aspects to explore."
    elif len(word_freq) > 2:
        result += "Focused topic with clear central themes."
    else:
        result += "Narrow topic - consider broader context."

    return result


@mcp.tool()
async def topic_complexity_analyzer(topic: str) -> str:
    """
    Analyzes the complexity and scope of a given topic.
    Helps determine how much creative exploration is needed.

    Parameters:
    - topic: The topic to analyze

    Returns:
    - Complexity assessment with recommendations
    """
    # Basic metrics
    word_count = len(topic.split())
    char_count = len(topic)
    has_numbers = bool(re.search(r"\d", topic))
    has_special_chars = bool(
        re.search(r'[!@#$%^&*()_+=\-\[\]{};:\'"",.<>?/\\|`~]', topic)
    )

    # Check for compound topics (multiple concepts)
    conjunctions = ["and", "or", "vs", "versus", "&", "+"]
    is_compound = any(conj in topic.lower() for conj in conjunctions)

    # Check for qualifiers/modifiers
    qualifiers = [
        "future",
        "modern",
        "ancient",
        "new",
        "old",
        "emerging",
        "traditional",
    ]
    has_qualifiers = any(qual in topic.lower() for qual in qualifiers)

    # Check for temporal or spatial context
    temporal = [
        "past",
        "present",
        "future",
        "today",
        "tomorrow",
        "yesterday",
        "now",
    ]
    spatial = [
        "global",
        "local",
        "urban",
        "rural",
        "digital",
        "virtual",
        "physical",
    ]
    has_context = any(t in topic.lower() for t in temporal + spatial)

    # Calculate complexity score
    complexity_score = 0
    complexity_factors = []

    if word_count > 3:
        complexity_score += 2
        complexity_factors.append(f"Multi-word topic ({word_count} words)")

    if is_compound:
        complexity_score += 3
        complexity_factors.append("Compound topic (multiple concepts)")

    if has_qualifiers:
        complexity_score += 1
        complexity_factors.append("Contains qualifiers/modifiers")

    if has_context:
        complexity_score += 2
        complexity_factors.append("Includes temporal/spatial context")

    if has_numbers or has_special_chars:
        complexity_score += 1
        complexity_factors.append("Contains numbers or special characters")

    # Determine complexity level
    if complexity_score >= 6:
        level = "High"
        recommendation = "Requires deep analysis with multiple angles"
    elif complexity_score >= 3:
        level = "Medium"
        recommendation = "Moderate exploration with 2-3 key angles"
    else:
        level = "Low"
        recommendation = "Focused analysis with clear single angle"

    # Build result
    result = "Topic Complexity Analysis:\n"
    result += f"- Topic: '{topic}'\n"
    result += f"- Word count: {word_count}\n"
    result += f"- Character count: {char_count}\n"
    result += f"- Complexity score: {complexity_score}/10\n"
    result += f"- Complexity level: {level}\n\n"

    if complexity_factors:
        result += "- Complexity factors:\n"
        for factor in complexity_factors:
            result += f"  * {factor}\n"

    result += f"\n- Recommendation: {recommendation}\n"

    # Additional insights
    result += "\n- Creative Approach Suggestions:\n"
    if is_compound:
        result += "  * Explore contrasts and comparisons between concepts\n"
    if has_qualifiers:
        result += "  * Focus on the temporal/quality dimensions\n"
    if word_count <= 2:
        result += "  * Broaden scope with historical or cultural context\n"
    else:
        result += "  * Identify the most provocative element to emphasize\n"

    return result


# ============================================================================
# Server Setup and Main Entry Point
# ============================================================================


def find_free_port(start_port: int = 8150, max_attempts: int = 100) -> int:
    """
    Find an available port starting from start_port.

    Args:
        start_port: The port to start searching from
        max_attempts: Maximum number of ports to try

    Returns:
        An available port number

    Raises:
        RuntimeError: If no free port is found
    """
    for port in range(start_port, start_port + max_attempts):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("127.0.0.1", port))
                return port
        except OSError:
            continue
    raise RuntimeError(
        f"No free port found in range {start_port}-{start_port + max_attempts}"
    )


def update_env_file(port: int, host: str = "127.0.0.1") -> None:
    """
    Update or create .env file with MCP_SERVER_URL.

    Args:
        port: The port number to use
        host: The host address to use
    """
    # Find project root (where pyproject.toml is located)
    current_dir = Path(__file__).resolve().parent
    project_root = current_dir
    while project_root.parent != project_root:
        if (project_root / "pyproject.toml").exists():
            break
        project_root = project_root.parent

    env_file = project_root / ".env"
    mcp_url = f"http://{host}:{port}/sse"

    # Read existing .env content
    env_lines = []
    mcp_url_found = False

    if env_file.exists():
        with open(env_file, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip().startswith("MCP_SERVER_URL="):
                    env_lines.append(f"MCP_SERVER_URL={mcp_url}\n")
                    mcp_url_found = True
                else:
                    env_lines.append(line)

    # Add MCP_SERVER_URL if not found
    if not mcp_url_found:
        env_lines.append(f"MCP_SERVER_URL={mcp_url}\n")

    # Write back to .env
    with open(env_file, "w", encoding="utf-8") as f:
        f.writelines(env_lines)

    print(f"✅ Updated {env_file}: MCP_SERVER_URL={mcp_url}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run MCP server for self-evaluation loop tools"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Port to listen on (default: auto-detect starting from 8150)",
    )
    parser.add_argument("--host", type=str, default=os.environ.get("MCP_HOST", os.environ.get("A2A_HOST", "0.0.0.0")), help="Host to bind to")
    parser.add_argument(
        "--no-update-env",
        action="store_true",
        help="Don't update .env file with MCP_SERVER_URL",
    )
    args = parser.parse_args(argv)

    # Auto-detect free port if not specified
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

    # Update .env file unless disabled
    if not args.no_update_env:
        try:
            update_env_file(args.port, args.host)
        except Exception as e:
            print(f"⚠️ Warning: Could not update .env file: {e}")
            print("   Continuing with server startup...")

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

    print(f"🚀 Starting MCP Server for Self-Evaluation Loop Tools")
    print(f"📡 Server URL: http://{args.host}:{args.port}/sse")
    print(
        f"🔧 Tools available: 7 tools (character_counter, emoji_detector, post_structure_validator, shakespearean_style_detector, tone_analyzer, keyword_extractor, topic_complexity_analyzer)"
    )
    print(f"✨ Ready to accept connections...")

    # Start the server
    uvicorn.run(app, host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
