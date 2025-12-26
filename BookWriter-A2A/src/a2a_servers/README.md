# BookWriter-A2A

This directory contains three independent A2A (Agent-to-Agent) servers for automated book writing, each running specialized CrewAI agents.

## Architecture

Each server follows a three-layer architecture:

```
┌─────────────────────────────────────┐
│  __main__.py (Layer 1)              │  Server entry point
│  - A2A server initialization        │
│  - Port configuration                │
│  - AgentCard definition              │
│  - Request handler setup             │
└──────────────┬──────────────────────┘
               │
┌──────────────▼──────────────────────┐
│  agent_executor.py (Layer 2)        │  A2A protocol bridge
│  - RequestContext parsing            │
│  - Task execution coordination       │
│  - Response formatting               │
│  - Langfuse tracing integration      │
└──────────────┬──────────────────────┘
               │
┌──────────────▼──────────────────────┐
│  agent.py (Layer 3)                 │  CrewAI agent wrapper
│  - Crew instance management          │
│  - MCP adapter lifecycle             │
│  - Result processing                 │
└──────────────┬──────────────────────┘
               │
┌──────────────▼──────────────────────┐
│  <name>_crew.py (Layer 4)           │  CrewAI crew definition
│  - Agent definitions (@agent)        │
│  - Task definitions (@task)          │
│  - Crew configuration (@crew)        │
│  - Output models (Pydantic)          │
└─────────────────────────────────────┘
```

## Servers

### 1. Outline Generator (`outline_generator/`)

**Purpose**: Researches topics and creates comprehensive book outlines with 4-8 chapters.

**Input** (JSON):
```json
{
  "topic": "Latest trends in AI across different industries",
  "goal": "Provide comprehensive overview of AI in 2024..."
}
```

**Output** (JSON):
```json
{
  "chapters": [
    {
      "title": "Introduction to AI in 2024",
      "description": "Overview of current AI landscape..."
    },
    {
      "title": "AI in Healthcare",
      "description": "Medical diagnosis, drug discovery..."
    }
  ]
}
```

**Agents:**
- Expert Research Agent - Web research and data gathering
- Strategic Book Structure Architect - Outline planning and organization

**Tools:**
- `bocha_websearch_tool` - Topic research
- `extract_keywords` - Theme identification

**Port**: 10001

**Command**:
```bash
uv run outline_server
```

### 2. Chapter Writer (`chapter_writer/`)

**Purpose**: Writes detailed chapters based on outline descriptions.

**Input** (JSON):
```json
{
  "chapter_number": 1,
  "title": "Introduction to AI in 2024",
  "description": "Overview of current AI landscape and key trends",
  "context": {
    "book_topic": "AI trends in 2024",
    "total_chapters": 7
  }
}
```

**Output**: Markdown formatted chapter content (~3000 words)

**Agents:**
- Specialized Chapter Research Agent - In-depth topic research
- Professional Chapter Content Writer - Content generation

**Tools:**
- `bocha_websearch_tool` - Chapter-specific research
- `extract_keywords` - Content focus identification

**Port**: 10002

**Command**:
```bash
uv run chapter_server
```

### 3. Book Reviewer (`book_reviewer/`)

**Purpose**: Performs quality assurance and editorial review of complete books.

**Input** (JSON):
```json
{
  "book_title": "The Current State of AI in 2024",
  "chapters": [
    {
      "number": 1,
      "title": "Introduction to AI in 2024",
      "content": "# Introduction to AI in 2024\n\nContent..."
    }
  ]
}
```

**Output**: Comprehensive review report with quality assessment

**Agent:**
- Senior Book Editor and Quality Assurance Specialist

**Tools:**
- `validate_markdown_structure` - Format validation
- `analyze_chapter_quality` - Word count and structure metrics
- `count_words` - Statistics gathering
- `check_content_consistency` - Cross-reference validation

**Port**: 10003

**Command**:
```bash
uv run reviewer_server
```

## Running Servers

### Individual Server

```bash
# Start outline generator
uv run outline_server

# Start chapter writer
uv run chapter_server

# Start book reviewer
uv run reviewer_server
```

### All Servers (Manual)

```bash
# Terminal 1 - MCP Server (required first)
uv run mcp_server

# Terminal 2 - Outline Generator
uv run outline_server

# Terminal 3 - Chapter Writer
uv run chapter_server

# Terminal 4 - Book Reviewer
uv run reviewer_server
```

### Automated (Recommended)

```bash
# Starts all servers automatically
python test.py
```

## Configuration

### Auto-Configuration

Servers automatically:
1. Detect available ports (starting from default)
2. Update `.env` with their URLs
3. Register AgentCard with capabilities
4. Initialize Langfuse tracing (if configured)

**Environment variables updated:**
- `OUTLINE_GENERATOR_URL` (also `OUTLINE_CREW_URL` for backward compatibility)
- `CHAPTER_WRITER_URL`
- `BOOK_REVIEWER_URL`

### Manual Configuration

Override auto-configuration:
```bash
# Custom port
uv run outline_server --port 10005

# Custom host
uv run chapter_server --host 0.0.0.0

# Disable .env updates
uv run reviewer_server --no-update-env
```

### Agent Configuration Files

Each server has YAML configuration:

```
BookWriter-A2A/
├── config/
│   ├── agents.yaml       # Agent roles, goals, backstories
│   └── tasks.yaml        # Task descriptions and expected outputs
```

**Example** (`config/agents.yaml`):
```yaml
researcher:
  role: Expert Research Agent
  goal: Conduct thorough research on {topic}
  backstory: Experienced researcher with expertise in web search...
```

## Development

### Creating a New Server

1. **Copy existing server structure:**
```bash
cp -r outline_generator my_new_server
```

2. **Update files:**
- `__main__.py` - Change server name, port, AgentCard
- `agent.py` - Update crew instance name
- `agent_executor.py` - Modify input/output handling
- `<name>_crew.py` - Define agents and tasks
- `config/*.yaml` - Configure agent behavior

3. **Register in `pyproject.toml`:**
```toml
[project.scripts]
my_server = "a2a_servers.my_new_server.__main__:main"
```

4. **Add to orchestrator:**
```python
# In src/orchestrator/orchestrator.py
MY_SERVER_URL = os.getenv("MY_SERVER_URL", "http://localhost:10004")
```

### Testing Individual Servers

Test with direct A2A protocol calls:

```bash
# Test outline generator
curl -X POST http://localhost:10001/v1/tasks \
  -H "Content-Type: application/json" \
  -d '{
    "message": {
      "role": "user",
      "parts": [{
        "kind": "text", 
        "text": "{\"topic\":\"AI trends\",\"goal\":\"Overview of AI\"}"
      }]
    }
  }'
```

### Debugging

**Enable detailed logging:**
```python
# In __main__.py
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
```

**Use test.py with logging:**
```bash
python test.py --log
# Logs saved to logs/test_run_*/
```

**Check trace data:**
```bash
# View Langfuse traces
cat test_results/run_*/langfuse_trace.json | jq '.observations[] | select(.type=="AGENT")'
```

## MCP Tool Integration

All servers connect to MCP tool server for utilities:

**Connection in CrewAI:**
```python
# In <name>_crew.py
from crewai_tools import MCPServerAdapter

mcp_adapter = MCPServerAdapter(
    server_url=os.environ.get("MCP_SERVER_URL"),
    timeout=30.0
)

# Use in agent
@agent
def researcher(self) -> Agent:
    return Agent(
        tools=self.mcp_adapter.list_tools(),
        ...
    )
```

**Lifecycle management:**
```python
# In agent.py
with self.crew_instance.mcp_adapter as tools:
    result = self.crew_instance.crew().kickoff(inputs=data)
```

## Performance Optimization

### Concurrent Execution

Chapter Writer supports batched concurrent execution:

```python
# In orchestrator
max_concurrent = 4  # Process 4 chapters at once
for batch in chunk_list(chapters, max_concurrent):
    await asyncio.gather(*[write_chapter(ch) for ch in batch])
```

### Timeout Configuration

Adjust timeouts for long-running operations:

```python
# In agent_executor.py
mcp_adapter = MCPServerAdapter(
    server_url=MCP_SERVER_URL,
    timeout=60.0  # Increase for complex research
)
```

### Caching (Future Enhancement)

Consider caching research results:
- Cache web search results by topic
- Reuse keyword extraction
- Store outline templates

## Troubleshooting

### Server Won't Start

**Port conflict:**
```bash
# Check port usage
lsof -i :10001

# Kill process
pkill -f outline_server
```

**Missing dependencies:**
```bash
uv sync
```

**MCP server not running:**
```bash
# Start MCP server first
uv run mcp_server
```

### Agent Execution Errors

**MCP tool failures:**
- Check MCP server logs
- Verify `MCP_SERVER_URL` in `.env`
- Test tool availability: `curl http://127.0.0.1:8123/sse`

**LLM errors:**
- Verify `OPENAI_API_KEY` in `.env`
- Check API quota and rate limits
- Review model name (`MODEL_NAME` in `.env`)

**Timeout errors:**
- Increase timeout in agent executor
- Reduce batch size in orchestrator
- Check network connectivity

### Quality Issues

**Low word count:**
- Review agent prompts in `config/tasks.yaml`
- Check if web search is working
- Verify LLM model capabilities

**Poor structure:**
- Update agent backstory in `config/agents.yaml`
- Provide more detailed task descriptions
- Use output validation tools

**Inconsistent content:**
- Enable book reviewer validation
- Add cross-reference checks
- Review agent collaboration prompts

## Dependencies

Each server requires:

```toml
crewai[tools]>=0.85.0     # Multi-agent framework
crewai-tools[mcp]         # MCP integration
a2a-sdk>=0.3.0            # A2A protocol
uvicorn>=0.30.0           # ASGI server
langchain-openai>=0.2.1   # LLM integration
langfuse>=2.0.0           # Tracing (optional)
python-dotenv>=1.0.0      # Configuration
```

## Additional Resources

- [CrewAI Documentation](https://docs.crewai.com) - Agent framework
- [A2A SDK](https://github.com/google/a2a) - Protocol specification
- [MCP Protocol](https://modelcontextprotocol.io) - Tool server standard
- Main README for architecture overview
- `../orchestrator/README.md` for workflow details
- `../tools/README.md` for MCP tools
