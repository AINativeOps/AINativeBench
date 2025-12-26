# Shakespeare X Post Generator (CrewAI + MCP)

A CrewAI-based system that generates Shakespeare-style X (Twitter) posts through automated iterative quality improvement. The system analyzes topics, generates content in Shakespearean style, and validates output through self-evaluation loops.

## Project Overview

This project implements a three-stage workflow:
1. **Topic Analysis**: Extract key insights and creative angles
2. **Content Generation**: Create Shakespearean-style posts (200-280 characters)
3. **Quality Review**: Validate against style, structure, and tone requirements

The workflow iterates up to 5 times (configurable) until validation passes or maximum attempts are reached.

### Architecture

The system uses **Pure CrewAI** architecture with direct crew invocation. Key components:
- **Orchestrator**: Coordinates workflow execution and retry logic
- **Three CrewAI Crews**: Specialized agents for analysis, generation, and review
- **MCP Server**: Provides validation and analysis tools via Model Context Protocol

### Project Structure

```
self_evaluation_loop_flow-MCP/
├── src/
│   ├── crews/                          # Three specialized CrewAI crews
│   │   ├── topic_analyzer/             # Analyzes topics
│   │   │   ├── topic_analyzer_crew.py  # Uses keyword_extractor, topic_complexity_analyzer
│   │   │   └── config/
│   │   │       ├── agents.yaml         # Agent definitions
│   │   │       └── tasks.yaml          # Task definitions
│   │   ├── content_generator/          # Generates Shakespeare posts
│   │   │   ├── shakespeare_generator_crew.py
│   │   │   └── config/
│   │   └── post_reviewer/              # Validates posts
│   │       ├── post_review_crew.py     # Uses all validation tools
│   │       └── config/
│   ├── orchestrator/
│   │   └── orchestrator.py             # Main workflow coordinator
│   ├── tools/
│   │   └── mcp_server.py               # MCP server with 7 tools
│   └── shared/
│       ├── types.py                    # Pydantic data models
│       └── server_config.py            # Configuration utilities
├── test_cases/                         # Test case JSON files (60 cases)
├── test_results/                       # Generated posts and metadata
├── test.py                             # Automated test runner
├── pyproject.toml                      # Dependencies and scripts
└── .env                                # Configuration (API keys, ports)
```

### Workflow

1. **Topic Analysis**: Extracts key insights and creative angles from the topic
2. **Content Generation**: Creates Shakespearean-style post based on topic insights
3. **Quality Evaluation**: Validates character count, structure, style, and tone
4. **Iterative Refinement**: Regenerates content with feedback if validation fails
5. **Result Saving**: Saves validated post or best attempt with metadata

## Installation

### Requirements

- Python >=3.10 <3.14
- uv (recommended) or pip

### Setup

1. Install dependencies:
```bash
# Using uv (recommended)
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync

# Or using pip
pip install -e .
```

2. Configure environment:
```bash
cp .env.example .env
```

3. Add your OpenAI API key to `.env`:
```
OPENAI_API_KEY=your_api_key_here
```

## Usage

### Method 1: Automated Testing (Recommended)

**test.py** - One-click test runner that executes all test cases:

```bash
# Run all test cases (no logs)
python test.py

# Run with detailed logging (recommended)
python test.py --log
# or
python test.py -l
```

**What test.py does:**
1. Cleans up any leftover MCP server processes from previous runs
2. Starts the MCP server automatically (port 8150+)
3. Executes orchestrator for each test case in `test_cases/` directory
4. Displays test summary with pass/fail status for each case
5. Saves logs to `logs/test_run_<timestamp>/` (with --log flag)
6. Cleans up MCP server on exit

**Output:**
- Test results in `test_results/run_<timestamp>/`
- Logs in `logs/test_run_<timestamp>/` (if logging enabled)
- Console summary showing success/failure for each test case

### Method 2: Manual Execution

For running individual test cases or debugging:

#### Step 1: Start MCP Server

**mcp_server.py** - Provides 7 validation and analysis tools:

```bash
# Start with auto-detected port (default: 8150+)
uv run mcp_server

# Specify custom port
uv run mcp_server --port 8200

# Disable .env auto-update
uv run mcp_server --no-update-env
```

**MCP Server Features:**
- Auto-detects free port starting from 8150
- Automatically updates `MCP_SERVER_URL` in `.env` file
- Provides 7 tools: character_counter, emoji_detector, post_structure_validator, shakespearean_style_detector, tone_analyzer, keyword_extractor, topic_complexity_analyzer
- Server URL: `http://127.0.0.1:<port>/sse`

#### Step 2: Run Orchestrator

**orchestrator.py** - Executes the complete workflow:

```bash
# Run a single test case
uv run shakespeare_orchestrator test_cases/001.json

# Or use filename without path/extension
uv run shakespeare_orchestrator 001
```

**Orchestrator Behavior:**
- Loads test case from `test_cases/<name>.json`
- Executes three-stage workflow: analyze → generate → review
- Retries up to 5 times (configurable via `MAX_RETRY_COUNT`)
- Saves results to `test_results/run_<timestamp>/`
- Includes Langfuse tracing support (optional)

### Test Cases

60 test cases located in `test_cases/` directory (001.json - 060.json).

Test cases cover various topics including technology, society, culture, and philosophy.

### Creating Custom Test Cases

Create a JSON file in `test_cases/` directory:

```json
{
  "topic": "Your topic here"
}
```

**Field:**
- `topic` (required): The topic for Shakespeare-style X post generation

### Output

Results are saved to `test_results/run_<timestamp>/`:

- `x_post.md`: Successfully validated post
- `x_post_failed.md`: Best attempt if validation failed
- `metadata.json`: Run metadata including retry count, duration, and status
- `langfuse_trace.json`: Tracing data (if Langfuse is configured)

## Main Components

### 1. MCP Server (mcp_server.py)

Provides 7 tools for validation and analysis:

**Validation Tools:**
- `character_counter_tool`: Validates 200-280 character range
- `emoji_detector_tool`: Detects and reports emoji presence
- `post_structure_validator`: Validates 1-3-1 structure (1 hook + 3 supporting + 1 summary)
- `shakespearean_style_detector`: Analyzes archaic language, phrases, and style authenticity
- `tone_analyzer`: Checks for sarcastic and playful tone

**Analysis Tools:**
- `keyword_extractor`: Extracts key concepts from topics
- `topic_complexity_analyzer`: Analyzes topic complexity and recommends approach

**Configuration:**
- Auto-detects free port (default: 8150+)
- Auto-updates `.env` with `MCP_SERVER_URL`
- SSE-based communication

### 2. Three CrewAI Crews

#### Topic Analyzer Crew
- **Agent**: Topic analyst with strategic thinking
- **Tools**: keyword_extractor, topic_complexity_analyzer
- **Output**: Topic insights and creative angles

#### Content Generator Crew
- **Agent**: Shakespeare expert with creative writing skills
- **Tools**: All 7 MCP tools for self-validation
- **Output**: 200-280 character Shakespeare-style X post
- **Features**: Incorporates topic insights and iterative feedback

#### Post Reviewer Crew
- **Agent**: Quality reviewer with critical analysis skills
- **Tools**: All validation tools
- **Output**: Structured validation result with feedback
- **Criteria**: Character count, no emojis, 1-3-1 structure, Shakespearean style, playful tone

### 3. Orchestrator (orchestrator.py)

Coordinates the complete workflow with retry logic:

**Workflow Steps:**
1. `analyze_topic()`: Invokes TopicAnalyzerCrew to extract insights
2. `generate_content_with_feedback_loop()`: Iterative generation and review
   - Generates post with ShakespeareGeneratorCrew
   - Validates with PostReviewCrew
   - Retries with feedback if validation fails
   - Continues until valid or max retries reached
3. `save_results()`: Saves post, metadata, and Langfuse traces

**Key Features:**
- Direct crew invocation (no HTTP/RPC overhead)
- Business logic retry loop (up to 5 attempts)
- Crew-level retry mechanism (up to 2 attempts)
- Langfuse tracing integration
- MCP adapter management

**Configuration:**
- `MAX_RETRY_COUNT`: Business logic retries (default: 5)
- `MAX_CREW_RETRIES`: Crew-level retries (default: 2)
- `OPENAI_API_KEY`: Required
- `MCP_SERVER_URL`: Auto-configured by MCP server

### 4. Test Runner (test.py)

Automated test execution for all test cases:

**Features:**
- Pre-launch cleanup: Terminates leftover MCP processes
- Auto-start MCP server with port detection
- Sequential test execution for all cases in `test_cases/`
- Test summary with pass/fail status
- Optional logging to `logs/test_run_<timestamp>/`
- Graceful shutdown and cleanup

**Usage:**
```bash
python test.py          # Run all tests
python test.py --log    # Run with logging
```

**Output:**
- Console: Real-time progress and summary
- Logs: `logs/test_run_<timestamp>/mcp_server.log`, `orchestrator_<case>.log`
- Results: `test_results/run_<timestamp>/` for each test case

## Advanced Usage

### Custom Service Ports

```bash
# Specify custom ports
uv run topic_analyzer_server --port 20001
uv run content_generator_server --port 20002
uv run post_reviewer_server --port 20003
```

### Disable Auto .env Updates

```bash
uv run topic_analyzer_server --no-update-env
```

### Custom Configuration

Modify crew configurations:
- Edit `src/crews/*/config/agents.yaml` for agent definitions
- Edit `src/crews/*/config/tasks.yaml` for task definitions
- Modify crew files (`*_crew.py`) to customize logic and tool usage

## Development

### Project Scripts

Defined in `pyproject.toml`:
- `mcp_server`: Start the MCP server
- `topic_analyzer_server`: Start Topic Analyzer service
- `content_generator_server`: Start Content Generator service
- `post_reviewer_server`: Start Post Reviewer service
- `shakespeare_orchestrator`: Run the orchestrator

### Dependencies

Main dependencies:
- `crewai[tools]`: Multi-agent orchestration framework
- `crewai-tools[mcp]`: MCP integration for crewAI
- `mcp`: Model Context Protocol implementation
- `uvicorn`: ASGI server for A2A services
- `a2a-sdk`: A2A protocol implementation
- `httpx`: HTTP client for async communication
- `python-dotenv`: Environment variable management
- `pydantic`: Data validation
- `langfuse`: LLM tracing (optional)

## Key Features

### Self-Evaluation Loop
- Iterative generation with feedback incorporation
- Up to 5 retry attempts (configurable)
- Validation against multiple quality criteria
- Best attempt saved if validation fails

### Quality Validation
- Character count: 200-280 characters
- No emojis allowed
- 1-3-1 structure: 1 hook + 3 supporting + 1 summary
- Shakespearean language authenticity
- Sarcastic and playful tone

### Observability
- Langfuse tracing (optional)
- Detailed logging
- Metadata tracking (attempts, duration, status)
- Trace export to JSON

## Troubleshooting

### Common Issues

**Port already in use**:
- Services auto-detect free ports. If issues persist, specify a custom port with `--port`

**Service URLs not found**:
- Ensure all services are running before starting the orchestrator
- Check `.env` file for correct service URLs

**Orchestrator fails immediately**:
- Verify `OPENAI_API_KEY` is set in `.env`
- Check that all A2A services are accessible at the configured URLs
- Ensure MCP server is running

**Service startup fails**:
- Check logs in `logs/` directory if running with `--log`
- Verify Python version is 3.10-3.13
- Ensure all dependencies are installed: `uv sync`

## Advanced Configuration

### Environment Variables

Key settings in `.env`:

```bash
# Required
OPENAI_API_KEY=your_api_key

# Model configuration
MODEL_NAME=gpt-4o-mini         # Default model
TEMPERATURE=0.1                 # Generation temperature (0.0-1.0)
TOP_P=0.3                       # Top-p sampling

# Retry configuration
MAX_RETRY_COUNT=5               # Business logic retries
MAX_CREW_RETRIES=2              # Crew-level retries

# MCP Server (auto-configured)
MCP_SERVER_URL=http://127.0.0.1:8150/sse

# Optional: Langfuse tracing
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_HOST=http://localhost:3001
```

### Langfuse Integration

Optional LLM tracing and observability:

1. Set up Langfuse (local or cloud)
2. Configure environment variables in `.env`
3. Traces automatically saved to `test_results/run_*/langfuse_trace.json`
4. View traces at `{LANGFUSE_HOST}/trace/{trace_id}`

## Support

For more information about crewAI and A2A:
- [CrewAI Documentation](https://docs.crewai.com)
- [Google A2A Protocol](https://github.com/google/a2a)
- [MCP Documentation](https://modelcontextprotocol.io)
- [CrewAI GitHub](https://github.com/joaomdmoura/crewai)
- [CrewAI Discord](https://discord.com/invite/X4JWnZnxPb)

## License

This project is part of the crewAI examples collection.

---

**Quick Start Summary**:
```bash
# 1. Install dependencies
uv sync

# 2. Configure environment
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY

# 3. Run automated tests
python test.py --log

# 4. Check results
cat test_results/run_*/x_post.md
cat logs/test_run_*/orchestrator_*.log
```
