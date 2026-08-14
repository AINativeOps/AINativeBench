# SocialMediaManager-H_A2A

This directory contains the MCP (Model Context Protocol) tool server that provides reusable tools to CrewAI agents.

## Overview

The MCP server exposes domain-specific tools via HTTP SSE (Server-Sent Events) endpoint. CrewAI agents connect to this server using `MCPServerAdapter` and can invoke tools during task execution.

## File: `mcp_server.py`

Main MCP server implementation using FastMCP framework.

### Available Tools

#### Research Tools

**`bocha_websearch_tool`**
- **Purpose**: Perform web searches for research
- **Input**: Query string
- **Output**: Search results with titles, URLs, and summaries
- **Used by**: Outline Generator, Chapter Writer
- **API**: Requires `BOCHA_API_KEY` in `.env`

**`extract_keywords`**
- **Purpose**: Extract key themes and concepts from text
- **Input**: Text content
- **Output**: List of key themes with descriptions
- **Used by**: Outline Generator, Chapter Writer
- **Implementation**: LLM-based keyword extraction

#### Quality Assurance Tools

**`count_words`**
- **Purpose**: Count words in Markdown content
- **Input**: Markdown text
- **Output**: Word count statistics
- **Used by**: Book Reviewer

**`analyze_chapter_quality`**
- **Purpose**: Analyze chapter structure and quality metrics
- **Input**: Chapter title and content
- **Output**: Quality assessment with word count, sections, headings
- **Used by**: Book Reviewer

**`validate_markdown_structure`**
- **Purpose**: Validate Markdown formatting and structure
- **Input**: Markdown content
- **Output**: Validation results with issues found
- **Used by**: Book Reviewer

**`check_content_consistency`**
- **Purpose**: Check for cross-references and consistency
- **Input**: Chapter content
- **Output**: Consistency analysis
- **Used by**: Book Reviewer

## Running the Server

### Command Line

```bash
# Auto-detect port (starts at 8123)
uv run mcp_server

# Custom port
uv run mcp_server --port 8200

# Custom host
uv run mcp_server --host 0.0.0.0

# Disable .env updates
uv run mcp_server --no-update-env
```

### Automated

```bash
# Started automatically by test.py
python test.py
```

## Configuration

**Environment variables:**
```bash
# Auto-configured
MCP_SERVER_URL=http://127.0.0.1:8123/sse

# Required for web search
BOCHA_API_KEY=sk-your-bocha-key

# Required for keyword extraction
OPENAI_API_KEY=sk-your-openai-key
MODEL_NAME=gpt-4o-mini
```

## Tool Integration

### In CrewAI Agents

Tools are accessed via `MCPServerAdapter`:

```python
from crewai_tools import MCPServerAdapter
import os

# Initialize adapter
mcp_adapter = MCPServerAdapter(
    server_url=os.environ.get("MCP_SERVER_URL"),
    timeout=30.0
)

# Use in agent
@agent
def researcher(self) -> Agent:
    return Agent(
        role="Research Agent",
        goal="Conduct thorough research",
        tools=self.mcp_adapter.list_tools(),  # All MCP tools
        ...
    )
```

### Lifecycle Management

```python
# In agent.py
with self.crew_instance.mcp_adapter as tools:
    result = self.crew_instance.crew().kickoff(inputs=data)
# Adapter automatically disconnects
```

## Adding New Tools

### Tool Definition

```python
@mcp.tool()
async def my_custom_tool(input_data: str) -> str:
    """Tool description for LLM.
    
    Args:
        input_data: Clear description of parameter
    
    Returns:
        Description of what the tool returns
    """
    try:
        # Tool logic
        result = process(input_data)
        return f"Result: {result}"
    except Exception as e:
        return f"Error: {str(e)}"
```

### Best Practices

1. **Async Functions**: All tools must be async
2. **Type Hints**: Use proper type hints for parameters and return values
3. **Docstrings**: Clear descriptions help LLMs understand when to use the tool
4. **Error Handling**: Return error messages as strings, don't raise exceptions
5. **String Return**: Always return string results (MCP requirement)
6. **Deterministic**: Tools should be stateless and reproducible

### Testing Tools

Test tools using HTTP requests:

```bash
# List available tools
curl http://127.0.0.1:8123/sse

# Test tool invocation (requires SSE client)
# Use mcpx or CrewAI's MCPServerAdapter for testing
```

## Tool Categories

### Research Tools
- Web search integration
- Keyword extraction
- Content analysis

### Quality Assurance Tools
- Word counting
- Structure validation
- Consistency checking
- Markdown formatting

### Future Tool Ideas
- Fact checking
- Citation management
- Grammar checking
- Plagiarism detection
- SEO analysis
- Readability scoring

## Performance Considerations

**Timeout Configuration:**
```python
# In agent code
mcp_adapter = MCPServerAdapter(
    server_url=MCP_SERVER_URL,
    timeout=60.0  # Increase for slow operations
)
```

**Caching:**
- Web search results could be cached (not implemented)
- Keyword extraction results could be memoized
- Consider Redis for distributed caching

**Rate Limiting:**
- Bocha API has rate limits
- OpenAI API has rate limits
- Implement exponential backoff if needed

## Troubleshooting

**Server won't start:**
```bash
# Check port availability
lsof -i :8123

# Kill existing process
pkill -f mcp_server

# Check logs
uv run mcp_server
```

**Tools not available to agents:**
- Verify `MCP_SERVER_URL` in `.env`
- Check server is running before starting agents
- Review agent logs for connection errors

**Web search not working:**
- Verify `BOCHA_API_KEY` is set
- Check Bocha API quota
- Review server logs for API errors

**Keyword extraction fails:**
- Verify `OPENAI_API_KEY` is set
- Check OpenAI API quota
- Ensure model name is valid

## Dependencies

```toml
mcp>=1.14.0           # MCP protocol
httpx>=0.24.0         # HTTP client
langchain-openai      # LLM integration
python-dotenv         # Configuration
```

## Additional Resources

- [MCP Protocol Documentation](https://modelcontextprotocol.io)
- [FastMCP Documentation](https://github.com/jlowin/fastmcp)
- [CrewAI Tools Documentation](https://docs.crewai.com/tools/mcp)
- Main README for architecture overview
