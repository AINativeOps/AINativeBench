# MCP Tools for Book Writing

This directory contains tools served by `src/tools/mcp_server.py` via the Model Context Protocol (MCP). These tools are used by A2A servers to support research, analysis, and formatting tasks in the book-writing workflow.

## Tool Categories

### 1. Web Search

#### `bocha_websearch_tool(query: str, count: int = 3)`
- **Purpose**: Perform web search and return summarized results
- **Returns**: Title, URL, summary, site name, publish date (formatted)
- **Use case**: Research during outline/chapter generation

---

### 2. Text Analysis

#### `count_words(text: str)`
- Word/character counts and estimated reading time

#### `analyze_chapter_quality(chapter_content: str)`
- Section/paragraph metrics, estimated completeness vs 3,000-word target

#### `extract_keywords(text: str)`
- Top keywords with frequencies (stopwords filtered)

#### `check_content_consistency(text1: str, text2: str)`
- Keyword overlap and consistency level (High/Moderate/Low)

---

### 3. Markdown Utilities

#### `validate_markdown_structure(markdown_text: str)`
- Header hierarchy, unbalanced markers, long line checks

#### `create_table_of_contents(markdown_text: str)`
- Generates a markdown ToC from headers

#### `combine_chapters_to_book(chapter_titles: str, chapter_contents: str)`
- Combines multiple chapters into a single markdown document

---

## Tool Integration

All tools follow best practices:

1. **Clear Purpose**: Single responsibility per tool
2. **Docstrings**: Guide LLMs on when/how to use
3. **Error Handling**: Return meaningful messages
4. **Structured Output**: Human-readable, deterministic

---

## Adding New Tools

To create a new tool:

1. Use the `@tool` decorator with a descriptive name
2. Provide comprehensive docstring with Args and Returns
3. Implement error handling
4. Add to `__init__.py` exports
5. Import and add to relevant agent's `tools` list
6. Test thoroughly

Example:
See `mcp_server.py` for reference implementation using `@mcp.tool()` (FastMCP). Tools should be pure functions returning strings.

---

## Running the MCP Tool Server

```bash
uv run mcp_server
# Options: --port 8123 --host 127.0.0.1 --no-update-env
```

Defaults:
- Port auto-detect starting from 8123
- Updates `.env` with `MCP_SERVER_URL=http://<host>:<port>/sse` (unless `--no-update-env`)

---

## Performance Considerations

- Keep tool execution within reasonable time (< 30s recommended)
- Limit input/output sizes to avoid token limits

---

## Maintenance

When updating tools:
- Maintain backward compatibility
- Update docstrings
- Test with actual agents
- Document changes in agent YAML files if behavior changes
