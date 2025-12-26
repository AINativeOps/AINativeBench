# Shakespeare X Post Generator (A2A Architecture)

[English](./README.md) | [中文](./README-zh.md)

A CrewAI-based project implementing automated Shakespeare-style X post generation with self-evaluation workflow using A2A (Agent-to-Agent) architecture.

## Overview

This project demonstrates a multi-agent workflow where three independent AI services collaborate to generate, evaluate, and iteratively refine Shakespearean-style social media posts. The system uses HTTP/JSONRPC-based A2A protocol for inter-service communication.

### Architecture

The project implements **A2A (Agent-to-Agent) Protocol** with the following components:

- **MCP Server**: Provides validation and analysis tools via Model Context Protocol
- **Topic Analyzer Service**: Analyzes input topics and extracts key insights  
- **Content Generator Service**: Creates Shakespeare-style posts based on topic insights
- **Post Reviewer Service**: Validates posts against quality criteria
- **Orchestrator**: Coordinates the workflow and manages the self-evaluation loop

## Project Structure

```
shakespeare-x-post-a2a/
├── src/
│   ├── a2a_servers/              # Independent A2A services
│   │   ├── topic_analyzer/       # Topic analysis service (Port 10001)
│   │   │   ├── __main__.py      # Service entry point
│   │   │   ├── agent.py         # A2A agent wrapper
│   │   │   ├── agent_executor.py # A2A protocol handler
│   │   │   └── topic_analyzer_crew.py # CrewAI crew definition
│   │   ├── content_generator/    # Content generation service (Port 10002)
│   │   └── post_reviewer/        # Post review service (Port 10003)
│   ├── orchestrator/
│   │   └── orchestrator.py      # Workflow orchestration logic
│   ├── tools/
│   │   └── mcp_server.py        # MCP tool server (Port 8150+)
│   └── shared/
│       ├── types.py             # Data models
│       └── server_config.py     # Configuration utilities
├── test_cases/                   # Test case JSON files
├── test_results/                 # Output directory
├── test.py                       # Automated test runner
├── pyproject.toml               # Project dependencies and scripts
└── .env                         # Environment configuration
```

## Workflow

1. **Topic Analysis**: Topic Analyzer service extracts key insights and creative angles
2. **Content Generation**: Content Generator creates Shakespeare-style post (200-280 chars)
3. **Quality Review**: Post Reviewer validates structure, style, and tone
4. **Iteration**: Loop continues with feedback until validation passes or max retries reached
5. **Output**: Save validated post (or best attempt) with metadata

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

### Quick Start with test.py (Recommended)

The `test.py` script provides automated execution of all test cases:

```bash
# Run all test cases
python test.py

# Enable detailed logging
python test.py --log
```

**What test.py does:**
- Terminates any existing service processes on configured ports
- Starts all required services (MCP server + 3 A2A services)
- Executes all test cases from `test_cases/` directory
- Generates test summary with pass/fail status
- Stops all services on completion
- Saves logs to `logs/test_run_<timestamp>/` (when `--log` is used)

**Configuration:**
- Port settings are read from `.env` file
- Service startup waits: 6s for MCP, 8s for A2A services
- Outputs orchestrator logs per test case when logging is enabled

### Manual Service Management

For development or debugging, you can manage services manually:

#### 1. Start MCP Server (mcp_server.py)

The MCP server provides validation and analysis tools:

```bash
uv run mcp_server
# Auto-detects free port starting from 8150
# Updates MCP_SERVER_URL in .env automatically
```

**Available options:**
```bash
uv run mcp_server --port 9000        # Use specific port
uv run mcp_server --no-update-env    # Don't update .env file
```

**Tools provided:**
- `character_counter_tool`: Validates character count (200-280)
- `emoji_detector_tool`: Detects emoji presence
- `post_structure_validator`: Validates 1-3-1 structure
- `shakespearean_style_detector`: Analyzes Shakespearean language
- `tone_analyzer`: Checks sarcastic/playful tone
- `keyword_extractor`: Extracts topic keywords
- `topic_complexity_analyzer`: Analyzes topic complexity

#### 2. Start A2A Services

Each service runs independently:

```bash
# In separate terminals:
uv run topic_analyzer_server        # Port 10001
uv run content_generator_server     # Port 10002  
uv run post_reviewer_server         # Port 10003
```

Services auto-update their URLs in `.env` on startup.

#### 3. Run Orchestrator

The orchestrator coordinates the workflow:

```bash
# Run with a test case file
uv run shakespeare_orchestrator test_cases/case_flying_cars.json

# Or use just the case name
uv run shakespeare_orchestrator case_flying_cars
```

**Orchestrator behavior:**
- Reads service URLs from `.env`
- Executes: topic analysis → content generation loop → review → save
- Default max retries: 5 (set via `MAX_RETRY_COUNT` in `.env`)
- Saves results to `test_results/run_<timestamp>/`

### Test Cases

Test case files are JSON files in `test_cases/` directory:

```json
{
  "topic": "Your topic here",
  "description": "Optional description"
}
```

Existing test cases cover various topics (flying cars, AI ethics, climate change, etc.).

### Output Structure

Results are saved to `test_results/run_<timestamp>/`:

- `x_post.md` or `x_post_failed.md`: Generated post with topic and analysis
- `metadata.json`: Execution metadata (retries, duration, validation status)
- `langfuse_trace.json`: Tracing data (if Langfuse is configured)

## Core Components

### 1. test.py - Automated Test Runner

**Purpose**: Provides one-command execution of the entire system.

**Key functions:**
- `cleanup_existing_processes()`: Terminates processes on required ports
- `start_service(key)`: Starts individual service with logging
- `run_test_case(case_file)`: Executes orchestrator for a test case
- `main()`: Orchestrates full test workflow

**Usage examples:**
```bash
python test.py              # Run all tests, no logs
python test.py --log        # Run with detailed logging
```

### 2. mcp_server.py - MCP Tool Server

**Purpose**: Provides validation and analysis tools via Model Context Protocol.

**Implementation details:**
- Built with FastMCP framework
- Exposes 7 tools as async functions decorated with `@mcp.tool()`
- Auto-detects available ports starting from 8150
- Updates `.env` with `MCP_SERVER_URL` on startup

**Tool categories:**
- **Validation**: character counter, emoji detector, structure validator
- **Style analysis**: Shakespearean style detector, tone analyzer  
- **Topic analysis**: keyword extractor, complexity analyzer

**Startup:**
```bash
uv run mcp_server           # Auto port detection
uv run mcp_server --port 9000 --no-update-env  # Custom options
```

### 3. orchestrator.py - Workflow Coordinator

**Purpose**: Coordinates multi-service workflow with self-evaluation loop.

**Key classes and methods:**
```python
class ShakespeareOrchestrator:
    async def call_a2a_agent()      # HTTP/JSONRPC communication
    async def analyze_topic()        # Step 1: Topic analysis
    async def generate_content_with_feedback_loop()  # Steps 2-4
    def save_results()               # Step 5: Output saving
    async def run()                  # Main entry point
```

**Configuration (via .env):**
- `TOPIC_ANALYZER_URL`, `CONTENT_GENERATOR_URL`, `POST_REVIEWER_URL`
- `MAX_RETRY_COUNT`: Internal loop max retries (default: 5)
- `MAX_CREW_RETRIES`: Crew-level retries (default: 2)
- `OPENAI_API_KEY`: Required

**Execution:**
```bash
uv run shakespeare_orchestrator test_cases/case_name.json
```

### 4. A2A Services (topic_analyzer, content_generator, post_reviewer)

**Common structure:**
```
service_name/
├── __main__.py              # FastAPI server setup
├── agent.py                 # A2A agent wrapper
├── agent_executor.py        # Executes CrewAI crew with A2A protocol
├── {service}_crew.py        # CrewAI crew definition
└── config/
    ├── agents.yaml          # Agent definitions
    └── tasks.yaml           # Task definitions
```

**Service responsibilities:**
- **Topic Analyzer**: Uses `keyword_extractor` and `topic_complexity_analyzer` tools
- **Content Generator**: Uses all validation tools for self-checking
- **Post Reviewer**: Validates against criteria (200-280 chars, no emoji, 1-3-1 structure, Shakespearean style)

**Startup:**
```bash
uv run topic_analyzer_server        # Port 10001
uv run content_generator_server     # Port 10002
uv run post_reviewer_server         # Port 10003
```

Each service auto-updates its URL in `.env` on startup unless `--no-update-env` is specified.

## Configuration

### Service Ports

Default ports (configurable via `--port` flag):
- MCP Server: 8150+ (auto-detected)
- Topic Analyzer: 10001
- Content Generator: 10002  
- Post Reviewer: 10003

### Agent Configuration

Each service has YAML configuration files:
- `agents.yaml`: Defines agent roles, goals, backstories
- `tasks.yaml`: Defines tasks, descriptions, expected outputs

Modify these files and `*_crew.py` to customize behavior.

### Environment Variables

Required in `.env`:
```bash
OPENAI_API_KEY=your_key_here
```

Auto-managed by services:
```bash
MCP_SERVER_URL=http://127.0.0.1:8150/sse
TOPIC_ANALYZER_URL=http://localhost:10001
CONTENT_GENERATOR_URL=http://localhost:10002
POST_REVIEWER_URL=http://localhost:10003
```

Optional:
```bash
MAX_RETRY_COUNT=5          # Orchestrator internal loop retries
MAX_CREW_RETRIES=2         # Crew-level retries
LANGFUSE_SECRET_KEY=...    # For tracing
LANGFUSE_PUBLIC_KEY=...
LANGFUSE_HOST=http://localhost:3000
```

## Development

### Project Commands

Defined in `pyproject.toml` `[project.scripts]`:

```bash
uv run mcp_server                   # Start MCP server
uv run topic_analyzer_server        # Start Topic Analyzer
uv run content_generator_server     # Start Content Generator  
uv run post_reviewer_server         # Start Post Reviewer
uv run shakespeare_orchestrator     # Run orchestrator
```

### Key Dependencies

- **crewai[tools]** (>=0.85.0): Multi-agent framework
- **crewai-tools[mcp]**: MCP integration
- **mcp** (>=1.14.0): Model Context Protocol
- **a2a-sdk** (>=0.3.0): A2A protocol implementation
- **uvicorn** (>=0.30.0): ASGI server
- **httpx** (>=0.24.0): Async HTTP client
- **langfuse** (>=2.0.0): LLM observability (optional)

Full dependency list in `pyproject.toml`.

## Architecture Notes

### A2A vs Flow Architecture

| Aspect | Flow | A2A (this project) |
|--------|------|--------------------|
| Deployment | Single process | Multi-process |
| Communication | Function calls | HTTP/JSONRPC |
| Scalability | Vertical | Horizontal |
| Fault isolation | None | Per-service |
| Observability | Basic | OpenTelemetry + Langfuse |

A2A architecture provides better scalability, fault isolation, and observability at the cost of additional deployment complexity.

## Troubleshooting

**Port conflicts**: Services auto-detect free ports. Use `--port` flag to specify custom ports if needed.

**Service connection errors**: Ensure all services are running before starting orchestrator. Check `.env` for correct URLs.

**Orchestrator fails**: 
- Verify `OPENAI_API_KEY` in `.env`
- Confirm all services are accessible
- Check service logs in `logs/` (when using `test.py --log`)

**Dependencies**: Run `uv sync` to ensure all packages are installed.

## Observability (Optional)

To enable LLM tracing with Langfuse, add to `.env`:

```bash
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_HOST=http://localhost:3000
```

Traces are saved to `test_results/run_*/langfuse_trace.json`.

## References

- [CrewAI Documentation](https://docs.crewai.com)
- [A2A Protocol](https://github.com/google/a2a)
- [Model Context Protocol](https://modelcontextprotocol.io)

## Quick Reference

```bash
# Installation
uv sync
cp .env.example .env
# Add OPENAI_API_KEY to .env

# Run all tests
python test.py --log

# Check results
cat test_results/run_*/x_post.md
```

## License

This project is part of the CrewAI examples collection.
