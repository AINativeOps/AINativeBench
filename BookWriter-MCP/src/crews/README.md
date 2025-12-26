# BookWriter-MCP

This directory contains three CrewAI crews for automated book writing. The orchestrator directly instantiates and calls these crews.

## Architecture (Simplified)

The architecture has been simplified from 5 layers to 2 layers:

```
┌─────────────────────────────────────┐
│  Orchestrator                       │  Workflow coordination
│  - Direct crew instantiation        │
│  - Synchronous function calls       │
│  - Result processing                │
└──────────────┬──────────────────────┘
               │ Direct import and call
┌──────────────▼──────────────────────┐
│  Crew Classes                       │  CrewAI crew definitions
│  - Agent definitions (@agent)       │
│  - Task definitions (@task)         │
│  - Crew configuration (@crew)       │
│  - Output models (Pydantic)         │
└──────────────┬──────────────────────┘
               │
┌──────────────▼──────────────────────┐
│  MCP Tool Server (port 8150)        │  Shared utilities
│  - Web search                       │
│  - Keyword extraction               │
│  - Quality analysis                 │
└─────────────────────────────────────┘
```

## Crews

### 1. Outline Generator (`outline_generator/`)

**Purpose**: Researches topics and creates comprehensive book outlines with 4-8 chapters.

**Input**:
```python
inputs = {
    "topic": "Latest trends in AI across different industries",
    "goal": "Provide comprehensive overview of AI in 2024..."
}
```

**Output**: `BookOutline` Pydantic model with chapters

**Agents:**
- Expert Research Agent - Web research and data gathering
- Strategic Book Structure Architect - Outline planning and organization

**Tools:**
- `bocha_websearch_tool` - Topic research
- `extract_keywords` - Theme identification

**Usage:**
```python
from crews.outline_generator.outline_generator import OutlineGenerator

crew = OutlineGenerator()
try:
    with crew.mcp_adapter as tools:
        result = crew.crew().kickoff(inputs={"topic": topic, "goal": goal})
finally:
    crew.stop()
```

### 2. Chapter Writer (`chapter_writer/`)

**Purpose**: Writes detailed chapters based on outline descriptions.

**Input**:
```python
inputs = {
    "chapter_title": "Introduction to AI in 2024",
    "chapter_description": "Overview of current AI landscape",
    "topic": "AI trends in 2024",
    "goal": "Comprehensive overview",
    "book_outline": [...]  # List of all chapters
}
```

**Output**: `Chapter` Pydantic model with title and content

**Agents:**
- Specialized Chapter Research Agent - In-depth topic research
- Professional Chapter Content Writer - Content generation

**Tools:**
- `bocha_websearch_tool` - Chapter-specific research
- `extract_keywords` - Content focus identification

**Usage:**
```python
from crews.chapter_writer.chapter_writer_crew import ChapterWriterCrew

crew = ChapterWriterCrew()
try:
    with crew.mcp_adapter as tools:
        result = crew.crew().kickoff(inputs=inputs)
finally:
    crew.stop()
```

### 3. Book Reviewer (`book_reviewer/`)

**Purpose**: Performs quality assurance and editorial review of complete books.

**Input**:
```python
inputs = {
    "topic": "AI trends in 2024",
    "goal": "Comprehensive overview",
    "title": "The Current State of AI in 2024",
    "book_outline": [...],
    "chapter_count": 7
}
```

**Output**: Review report with quality assessment

**Agent:**
- Senior Book Editor and Quality Assurance Specialist

**Tools:**
- `validate_markdown_structure` - Format validation
- `analyze_chapter_quality` - Word count and structure metrics
- `count_words` - Statistics gathering
- `check_content_consistency` - Cross-reference validation

**Usage:**
```python
from crews.book_reviewer.review_book_crew import ReviewBookCrew

crew = ReviewBookCrew()
try:
    with crew.mcp_adapter as tools:
        result = crew.crew().kickoff(inputs=inputs)
finally:
    crew.stop()
```

## Configuration

Each crew has YAML configuration:

```
BookWriter-MCP/
├── config/
│   ├── agents.yaml       # Agent roles, goals, backstories
│   └── tasks.yaml        # Task descriptions and expected outputs
├── <crew_name>.py        # CrewAI crew definition
└── __init__.py
```

**Example** (`config/agents.yaml`):
```yaml
researcher:
  role: Expert Research Agent
  goal: Conduct thorough research on {topic}
  backstory: Experienced researcher with expertise in web search...
```

## MCP Tool Integration

All crews connect to MCP tool server for utilities:

```python
# In <crew_name>.py
from crewai_tools import MCPServerAdapter

mcp_adapter = MCPServerAdapter({
    "url": os.environ.get("MCP_SERVER_URL", "http://127.0.0.1:8150/sse"),
    "transport": "sse"
})

# Use in agent
@agent
def researcher(self) -> Agent:
    filtered_tools = [
        tool for tool in self.mcp_adapter.tools 
        if tool.name in ["bocha_websearch_tool", "extract_keywords"]
    ]
    return Agent(tools=filtered_tools, ...)
```

**Lifecycle management:**
```python
with crew.mcp_adapter as tools:
    result = crew.crew().kickoff(inputs=data)
```

## Development

### Creating a New Crew

1. **Copy existing crew structure:**
```bash
cp -r outline_generator my_new_crew
```

2. **Update files:**
- `<crew_name>.py` - Define agents and tasks
- `config/*.yaml` - Configure agent behavior

3. **Import in orchestrator:**
```python
# In src/orchestrator/orchestrator.py
from crews.my_new_crew.my_new_crew import MyNewCrew
```

### Testing Individual Crews

Test with direct Python calls:

```python
from crews.outline_generator.outline_generator import OutlineGenerator

crew = OutlineGenerator()
try:
    with crew.mcp_adapter as tools:
        result = crew.crew().kickoff(
            inputs={"topic": "AI trends", "goal": "Overview"}
        )
        print(result)
finally:
    crew.stop()
```

## Troubleshooting

### MCP Connection Errors

**MCP tool failures:**
- Check MCP server is running: `lsof -i :8150`
- Start MCP server: `python test.py` (starts MCP automatically)
- Verify `MCP_SERVER_URL` in `.env`

### LLM Errors

- Verify `OPENAI_API_KEY` in `.env`
- Check API quota and rate limits
- Review model name (`MODEL_NAME` in `.env`)

### Quality Issues

**Low word count:**
- Review agent prompts in `config/tasks.yaml`
- Check if web search is working
- Verify LLM model capabilities

**Poor structure:**
- Update agent backstory in `config/agents.yaml`
- Provide more detailed task descriptions

## Dependencies

```toml
crewai[tools]>=0.85.0     # Multi-agent framework
crewai-tools[mcp]         # MCP integration
langchain-openai>=0.2.1   # LLM integration
python-dotenv>=1.0.0      # Configuration
```

## Additional Resources

- [CrewAI Documentation](https://docs.crewai.com) - Agent framework
- [MCP Protocol](https://modelcontextprotocol.io) - Tool server standard
- Main README for architecture overview
- `../orchestrator/README.md` for workflow details
- `../tools/README.md` for MCP tools
- `ROLLBACK_SUMMARY.md` for architecture changes
