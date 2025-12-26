# A2A Servers (Book Writing)

This directory contains three independent A2A (Agent-to-Agent) servers for the book-writing workflow. Each server is an HTTP service exposing a specialized agent.

## Architecture

Each server follows a three-layer architecture:

```
┌─────────────────────────────────────┐
│  __main__.py (Layer 1)              │  Entry point, server setup
│  - A2A server initialization        │
│  - Port configuration                │
│  - Request handler registration      │
└──────────────┬──────────────────────┘
               │
┌──────────────▼──────────────────────┐
│  agent_executor.py (Layer 2)        │  Execution logic
│  - Request parsing                   │
│  - Agent execution kickoff           │
│  - Response formatting               │
└──────────────┬──────────────────────┘
               │
┌──────────────▼──────────────────────┐
│  agent.py (Layer 3)                 │  Agent definition (CrewAI/LangGraph)
│  - Agent configuration               │
│  - Task definitions                  │
│  - Tool assignments                  │
└─────────────────────────────────────┘
```

## Servers

### 1. Outline Generator (`outline_generator/`)

- **Purpose**: Researches topic and generates a book outline with 4–8 chapters.
- **Default Port**: 10001
- **Command**:
  ```bash
  uv run outline_server
  ```
- **Input (JSON)**:
  ```json
  {
    "topic": "Book topic description",
    "goal": "Book goal and target audience"
  }
  ```
- **Output (JSON)**:
  ```json
  {
    "chapters": [
      { "title": "Chapter 1 title", "description": "What this chapter covers" },
      { "title": "Chapter 2 title", "description": "..." }
    ]
  }
  ```

### 2. Chapter Writer (`chapter_writer/`)

- **Purpose**: Writes a complete chapter (~3000 words) based on the outline and context.
- **Default Port**: 10002
- **Command**:
  ```bash
  uv run chapter_server
  ```
- **Input (JSON)**:
  ```json
  {
    "chapter_title": "Title of the chapter",
    "chapter_description": "Brief description of the chapter",
    "topic": "Book topic",
    "goal": "Book goal and audience",
    "book_outline": [{ "title": "...", "description": "..." }]
  }
  ```
- **Output (JSON)**:
  ```json
  {
    "title": "Same as input chapter_title (may be refined)",
    "content": "Markdown content of the chapter"
  }
  ```

### 3. Book Reviewer (`book_reviewer/`)

- **Purpose**: Reviews the complete book (structure/consistency/quality) and returns feedback.
- **Default Port**: 10003
- **Command**:
  ```bash
  uv run reviewer_server
  ```
- **Input (JSON)**:
  ```json
  {
    "topic": "Book topic",
    "goal": "Book goal",
    "title": "Book title",
    "book_outline": [{ "title": "...", "description": "..." }],
    "chapter_count": 8
  }
  ```
- **Output (JSON)**:
  ```json
  {
    "review": "Overall feedback and improvement suggestions"
  }
  ```

## Running Servers

### Individual Server

```bash
# Start a single server
uv run outline_server
uv run chapter_server
uv run reviewer_server
```

### All Servers

```bash
# Terminal 1
uv run outline_server

# Terminal 2
uv run chapter_server

# Terminal 3
uv run reviewer_server
```

Or use the automated test script:
```bash
python3 test.py  # Starts all servers automatically
```

## Configuration

Servers automatically:
1. Select available ports (or use configured ports from `.env`)
2. Update `.env` with their URLs (unless `--no-update-env`)
3. Propagate OpenTelemetry trace context from incoming HTTP requests

To disable auto-updating `.env`:
```bash
uv run outline_server --no-update-env
```

## Development

### Adding a New Server

1. Create directory structure:
```
new_server/
├── __init__.py
├── __main__.py           # Server entry point
├── agent.py              # CrewAI agent definition
├── agent_executor.py     # Execution logic
└── config/
    ├── agents.yaml       # Agent configuration
    └── tasks.yaml        # Task definitions
```

2. Register in `pyproject.toml`:
```toml
[project.scripts]
new_server = "a2a_servers.new_server.__main__:main"
```

3. Add to orchestrator workflow in `src/orchestrator/orchestrator.py`

### Debugging

Enable detailed logging:
```python
# In __main__.py
logging.basicConfig(level=logging.DEBUG)
```

View A2A protocol messages:
```bash
# Check server logs for incoming requests
# Logs show JSONRPC messages and execution traces
```

## Testing

Test individual servers with curl (A2A JSONRPC):

```bash
# Outline Generator
curl -X POST http://localhost:10001 \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "id": "test-123",
    "method": "message/send",
    "params": {
      "message": {
        "role": "user",
        "parts": [{
          "kind": "text",
          "text": "{\"topic\":\"Python Web Development\",\"goal\":\"Beginner-friendly book\"}"
        }],
        "messageId": "msg-123"
      }
    }
  }'

# Chapter Writer
curl -X POST http://localhost:10002 \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "id": "test-456",
    "method": "message/send",
    "params": {
      "message": {
        "role": "user",
        "parts": [{
          "kind": "text",
          "text": "{\"chapter_title\":\"Introduction\",\"chapter_description\":\"Overview\",\"topic\":\"Python Web Development\",\"goal\":\"Beginner-friendly\"}"
        }],
        "messageId": "msg-456"
      }
    }
  }'

# Book Reviewer
curl -X POST http://localhost:10003 \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "id": "test-789",
    "method": "message/send",
    "params": {
      "message": {
        "role": "user",
        "parts": [{
          "kind": "text",
          "text": "{\"topic\":\"Python Web Development\",\"goal\":\"Beginner-friendly\",\"title\":\"Python Web Development: A Complete Guide\",\"chapter_count\":8}"
        }],
        "messageId": "msg-789"
      }
    }
  }'
```

## Dependencies

Each server requires:
- `crewai[tools]` or `langgraph` (depending on server)
- `a2a-sdk` - A2A protocol implementation
- `uvicorn` - ASGI server
- `python-dotenv` - Environment configuration
- Access to MCP server (for tools)

## Troubleshooting

**Server won't start:**
- Check if port is already in use: `lsof -i :10001`
- Verify `.env` has valid `OPENAI_API_KEY`
- Ensure MCP server is running first

**Agent execution errors:**
- Check MCP server logs for tool call issues
- Verify agent configuration in `config/agents.yaml`
- Review task definitions in `config/tasks.yaml`

**Performance issues:**
- Consider increasing timeout in orchestrator
- Check OpenAI API rate limits
- Monitor server resource usage

## Additional Resources

- [A2A SDK Documentation](https://github.com/google/a2a)
- [CrewAI Documentation](https://docs.crewai.com)
- Main project README for architecture overview
