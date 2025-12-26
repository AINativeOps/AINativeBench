# A2A Book Writing System - Mixed Framework Implementation

Distributed book-writing system using **A2A (Agent-to-Agent)** architecture with three different AI frameworks: **AutoGen** (outline generation), **CrewAI** (chapter writing), and **LangGraph** (book review). Demonstrates how heterogeneous agents can collaborate through standardized HTTP/A2A protocol.

> **Framework Integration**: Shows practical integration of AutoGen, CrewAI, and LangGraph in a unified multi-agent workflow.

## Table of Contents

- [Architecture Overview](#architecture-overview)
- [Installation](#installation)
- [Usage Guide](#usage-guide)
  - [Quick Start: test.py](#quick-start-testpy)
  - [Manual Mode: Individual Components](#manual-mode-individual-components)
- [Project Structure](#project-structure)
- [Component Details](#component-details)
- [Output](#output)
- [Customizing the Template](#customizing-the-template)
- [Troubleshooting](#troubleshooting)
- [References](#references)

## Quick Start

```bash
# 1. Install dependencies
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync

# 2. Configure
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY

# 3. Run
python3 test.py
```

## Architecture Overview

The template architecture consists of:

**Core Components:**
- **Orchestrator**: Coordinates workflow execution and manages agent interactions
- **A2A Servers**: Independent services running specialized agents (AutoGen/CrewAI/LangGraph)
- **MCP Tool Server**: Provides reusable tools to all agents via Model Context Protocol
- **Test Automation**: Manages service lifecycle and validation

**Framework Assignment:**
- **Outline Generator** (port 10001): AutoGen agents for structured research and planning
- **Chapter Writer** (port 10002): CrewAI crew for content generation
- **Book Reviewer** (port 10003): LangGraph state machine for quality assurance

**Service Communication:**
```
┌──────────────────────────────────────────────────────┐
│  Orchestrator (book_orchestrator)                    │
│  - Workflow coordination                             │
│  - Task distribution                                 │
│  - Results aggregation                               │
└────────────────┬─────────────────────────────────────┘
                 │ HTTP + A2A Protocol
                 ↓
    ┌────────────┴────────────┬────────────────┐
    │                         │                │
    ↓                         ↓                ↓
┌──────────┐           ┌─────────────┐   ┌──────────┐
│ Outline  │           │   Chapter   │   │  Book    │
│   :10001 │           │   :10002    │   │ :10003   │
└──────────┘           └─────────────┘   └──────────┘
  AutoGen                 CrewAI           LangGraph
 (research)              (writing)         (review)
```

**Example Workflow** (Book Writing):
1. Generate a book outline with 4–8 chapters
2. Write each chapter (batched, concurrent)
3. Review the complete book for quality and consistency

Each agent operates independently with its own specialized capabilities.

## Installation

### Requirements

- **Python**: >=3.10, <3.14
- **Package Manager**: `uv` (recommended) or `pip`
- **OpenAI API Key**: Required for LLM calls

### Setup Steps

**1. Install uv package manager:**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**2. Clone and install dependencies:**
```bash
git clone <your-repo-url>
cd write_a_book_with_flows-A2A_mix
uv sync
```

**3. Configure environment variables:**
```bash
cp .env.example .env
```

Edit `.env` and set required variables (see `.env.example` for full list):
```bash
# Required
OPENAI_API_KEY=sk-your-actual-key-here
OPENAI_API_BASE=https://api.openai.com/v1
MODEL_NAME=gpt-4o

# Auto-configured by servers during startup (no manual edit needed)
MCP_SERVER_URL=http://127.0.0.1:8150/sse  # MCP auto-detects free port
OUTLINE_GENERATOR_URL=http://localhost:10001
CHAPTER_WRITER_URL=http://localhost:10002
BOOK_REVIEWER_URL=http://localhost:10003

# Optional: Web search
BOCHA_API_KEY=sk-...

# Optional: Enable tracing (requires Langfuse instance)
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_HOST=http://localhost:3001
```

**4. Verify installation:**
```bash
python3 test.py
```

This will validate configuration and run the example workflow.

## Usage Guide

### Quick Start: test.py

`test.py` is the primary entry point for running the complete book-writing system with automated service management.

**Run all test cases:**
```bash
python3 test.py

# Enable logging (saves all server outputs)
python3 test.py --log
python3 test.py -l  # Short form
```

**Execution flow:**
1. **Pre-flight checks**: Validates `.env` configuration and required API keys
2. **Port cleanup**: Terminates any residual processes on required ports (8150+, 10001-10003)
3. **Service startup**: Launches all 4 servers (MCP, AutoGen Outline, CrewAI Chapter, LangGraph Reviewer)
4. **Service verification**: Confirms each server is responding on its assigned port
5. **Test execution**: Runs orchestrator for each test case in `test_cases/` sequentially
6. **Result collection**: Saves generated books to `test_results/run_YYYYMMDD_HHMMSS/`
7. **Cleanup**: Gracefully terminates all services after completion

**Technical details:**
- Spawns each server as subprocess using `uv run <server_name>`
- Passes `--no-update-env` flag to prevent port conflicts during startup
- Sets 4-hour timeout per test case for long-running generation tasks
- Logs saved to `logs/test_run_YYYYMMDD_HHMMSS/` when `--log` enabled

---

### Manual Mode: Individual Components

For development or debugging, run components separately.

#### 1. MCP Tool Server: mcp_server.py

Provides reusable tools to all agents (AutoGen/CrewAI/LangGraph) via Model Context Protocol using Server-Sent Events (SSE).

**Start the server:**
```bash
uv run mcp_server

# Specify custom port
uv run mcp_server --port 8200

# Prevent .env updates
uv run mcp_server --no-update-env
```

**Behavior:**
- Auto-detects first available port starting from 8150
- Updates `.env` with `MCP_SERVER_URL=http://127.0.0.1:<port>/sse`
- Exposes tools via SSE endpoint at `/sse`

**Available tools:**
- `bocha_websearch_tool` - Web search using Bocha API (requires BOCHA_API_KEY)
- `extract_keywords` - Extract top N keywords from text using TF-IDF
- `count_words` - Word count and statistics (paragraphs, sentences, avg word length)
- `analyze_chapter_quality` - Quality metrics (word count, heading structure)
- `validate_markdown_structure` - Check markdown syntax and heading hierarchy
- `check_content_consistency` - Validate term usage across text segments
- `create_table_of_contents` - Generate TOC from markdown headings
- `combine_chapters_to_book` - Merge chapters into single document

**Configuration:**
- `--port`: Server port (default: auto-detect from 8150)
- `--host`: Bind address (default: 127.0.0.1)
- `--no-update-env`: Skip .env modification

**When to use**: Must be running before starting any A2A agent servers.

---

#### 2. A2A Agent Servers

Each agent server runs independently. They auto-configure ports and update `.env`.

**Start Outline Generator (AutoGen):**
```bash
uv run outline_server
```
- Default port: `10001`
- Framework: AutoGen multi-agent system
- Capability: Research topic and generate structured book outline (4–8 chapters)
- Agents: Research agent + Planning agent

**Start Chapter Writer (CrewAI):**
```bash
uv run chapter_server
```
- Default port: `10002`
- Framework: CrewAI crew
- Capability: Write detailed chapters (~3000 words) with research and examples
- Agents: Research agent + Content writer

**Start Book Reviewer (LangGraph):**
```bash
uv run reviewer_server
```
- Default port: `10003`
- Framework: LangGraph state machine
- Capability: Multi-step quality review and consistency checking
- Workflow: Structure validation → Quality analysis → Consistency check

**Options for all servers:**
```bash
uv run <server_name> --host localhost --port <custom_port> --no-update-env
```

**When to use**: Development, testing individual agents, or debugging agent behavior.

---

#### 3. Orchestrator: book_orchestrator

Coordinates the book-writing workflow by calling A2A agents via HTTP.

**Run orchestrator:**
```bash
uv run book_orchestrator <test_case_name>

# Examples
uv run book_orchestrator python_web_dev
uv run book_orchestrator ai_trends_2024
```

**Available test cases (see `test_cases/`):**
- `python_web_dev`
- `ai_trends_2024`
- `climate_tech`
- `remote_work`
- `blockchain_basics`

**What it does:**
1. Generates outline (chapters) based on topic/goal/title
2. Writes chapters in batches concurrently
3. Reviews the complete book
4. Saves results to `test_results/run_YYYYMMDD_HHMMSS/`
5. Generates Langfuse trace (if configured)

**Prerequisites**: All 4 servers (MCP + 3 agents) must be running before starting the orchestrator.

**Note**: This project does not include a `main.py`. Use `python3 test.py` for automated testing or `uv run book_orchestrator <test_case>` for manual execution.

## Project Structure

```
.
├── src/
│   ├── a2a_servers/
│   │   ├── outline_generator/   # Outline Generator server
│   │   ├── chapter_writer/      # Chapter Writer server
│   │   └── book_reviewer/       # Book Reviewer server
│   │       # Each server
│   │       # ├── __main__.py    # Server entry point (CLI)
│   │       # ├── agent.py       # Agent definition
│   │       # └── agent_executor.py
│   ├── orchestrator/
│   │   └── orchestrator.py      # Book-writing orchestrator (CLI: book_orchestrator)
│   ├── shared/
│   │   ├── types.py             # Pydantic models for book writing
│   │   └── server_config.py     # Port management, .env updates
│   └── tools/
│       └── mcp_server.py        # MCP tool server (FastMCP)
│
├── test_cases/                  # Test case JSONs (topic, goal, title)
├── test_results/                # Generated output
│   └── batch_process_traces.py  # Optional trace post-processing
├── test.py                      # Test automation runner
├── pyproject.toml               # Project configuration and CLI entry points
├── .env.example                 # Environment variables template
└── README.md
```

**Key files to modify for your use case:**
- `src/a2a_servers/*/`: Create your own agents
- `src/orchestrator/orchestrator.py`: Define your workflow logic
- `src/tools/mcp_server.py`: Add custom tools for agents
- `src/shared/types.py`: Define data models
- `test.py`: Adapt service startup and testing logic

## Component Details

### 1. A2A Agent Servers

**Purpose**: Independent HTTP services running specialized agents.

**Structure** (per agent in `src/a2a_servers/<agent_name>/`):
- `__main__.py`: Server initialization, port configuration, CLI options
- `agent.py`: Agent definition (role, goal, tools)
- `agent_executor.py`: A2A JSONRPC bridge and task execution

**How it works:**
1. Receives JSONRPC `message/send` via HTTP POST to the server root
2. Parses payload and delegates to the agent
3. Agent executes using configured tools (MCP or built-in)
4. Returns structured JSON in the JSONRPC response
5. Auto-configures port and updates `.env` on startup (unless `--no-update-env`)

**Agents in this template:**
- `outline_server`: Generate book outline (port 10001)
- `chapter_server`: Write chapters (port 10002)
- `reviewer_server`: Review complete book (port 10003)

**Customization**: Copy an existing server directory (e.g., `src/a2a_servers/outline_generator`) and modify `agent.py`/`agent_executor.py`.

---

### 2. Orchestrator

**Purpose**: Coordinates the book-writing workflow via HTTP/A2A protocol.

**File**: `src/orchestrator/orchestrator.py` (CLI: `uv run book_orchestrator <test_case>`)

**Key responsibilities:**
- Load test case (`topic`, `goal`, `title`)
- Call Outline → Chapter batches → Review
- Aggregate outputs and statistics
- Save results and traces

**How it works:**
1. Initializes HTTP client and tracing
2. Calls agents in sequence (chapters written in batches concurrently)
3. Saves combined book, chapters, and `metadata.json` to `test_results/run_*/`

**Customization**: Modify workflow logic, batching strategy, and payloads to match your use case.

---

### 3. MCP Tool Server

**Purpose**: Centralized tool server providing reusable utilities to agents.

**File**: `src/tools/mcp_server.py`

**Protocol**: Model Context Protocol (MCP) via HTTP SSE

**Example tools:**
- Web Search: `bocha_websearch_tool`
- Text Analysis: `count_words`, `analyze_chapter_quality`, `extract_keywords`, `check_content_consistency`
- Markdown: `validate_markdown_structure`, `create_table_of_contents`, `combine_chapters_to_book`

**How it works:**
1. Defines tools using `@mcp.tool()` decorator
2. Exposes tools via SSE endpoint
3. Agents call tools during execution

**Customization**: Add domain-specific tools for your agents.

---

### 4. Test Automation (test.py)

**Purpose**: Complete lifecycle management for development and testing.

**Features:**
- **Process cleanup**: Kills residual processes on ports
- **Service startup**: Launches all servers in correct order
- **Test execution**: Runs orchestrator for each test case
- **Result reporting**: Generates pass/fail summary
- **Graceful shutdown**: Stops all services

**Configuration**: Edit `SERVICES` dict to add/remove services.

---

### 5. Trace Post-Processing

**Purpose**: Clean Langfuse traces for better visualization.

**File**: `test_results/batch_process_traces.py`

**Usage:**
```bash
cd test_results
python3 batch_process_traces.py  # Process all runs
python3 batch_process_traces.py run_YYYYMMDD_HHMMSS  # Process specific run
```

**What it does**: Removes A2A infrastructure spans, keeping only agent logic traces.

## Output

Each run creates a timestamped directory in `test_results/`:

```
test_results/run_YYYYMMDD_HHMMSS/
├── <Book_Title>.md           # Complete book (combined chapters)
├── chapters/                 # Individual chapter files
│   ├── 01_<chapter>.md
│   └── ...
├── metadata.json             # Run info, book info, statistics, outline, review
└── langfuse_trace.json       # Trace (if enabled)
```

**metadata.json** contains:
- Run info: run_id, session_id, start/end time, test_case
- Book info: title, topic, goal
- Statistics: chapters_count, total_word_count, per-chapter words
- Outline and review summary

---

## Customizing the Template

### Step 1: Define Your Use Case

Identify the agents and workflow you need. Examples:
- **Document processing**: Reader → Analyzer → Summarizer
- **Content creation**: Researcher → Writer → Editor
- **Data analysis**: Collector → Processor → Reporter

### Step 2: Create Your Agents

1. **Copy an existing agent directory:**
   ```bash
   cp -r src/a2a_servers/outline_generator src/a2a_servers/your_agent
   ```

2. **Modify `agent.py`**: Define role, goal, backstory, and tools
3. **Modify `agent_executor.py`**: Implement task processing logic
4. **Update `__main__.py`**: Change agent name, port, and capabilities

5. **Register in `pyproject.toml`:**
   ```toml
   [project.scripts]
   your_agent_server = "a2a_servers.your_agent.__main__:main"
   ```

### Step 3: Define Data Models

Edit `src/shared/types.py` to define Pydantic models for your data exchange format.

### Step 4: Build Your Orchestrator

Modify `src/orchestrator/orchestrator.py`:
1. Change workflow logic to call your agents
2. Update input/output handling
3. Adjust parallelization strategy

### Step 5: Add Custom Tools (Optional)

Edit `src/tools/mcp_server.py`:
```python
@mcp.tool()
async def your_custom_tool(input_data: str) -> str:
    # Tool logic
    return result
```

### Step 6: Update Test Automation

Edit `test.py`:
1. Update `SERVICES` dict with your agent servers
2. Modify test case loader for your data format
3. Adjust result validation logic

---

## Troubleshooting

### Port Conflicts

**Check port usage:**
```bash
lsof -i :10001 -i :10002 -i :10003 -i :8123
```

**Kill processes:**
```bash
pkill -f outline_server
pkill -f chapter_server
pkill -f reviewer_server
pkill -f mcp_server
```

**Or use test.py cleanup:**
```bash
python3 test.py  # Automatically cleans up ports
```

### Service Startup Failures

**Verify configuration:**
- `.env` file exists with valid `OPENAI_API_KEY`
- Python version: `python3 --version` (must be 3.10-3.13)
- Dependencies installed: `uv sync`

**Check logs:**
- Each server outputs startup logs to terminal
- Look for MCP connection errors or missing environment variables

### Test Execution Errors

**Check metadata:**
```bash
cat test_results/run_YYYYMMDD_HHMMSS/metadata.json
```

**Common issues:**
- Agents not running (start all servers first)
- API rate limits (check OpenAI quota)
- Timeout errors (increase timeout in orchestrator)
- Invalid test data (verify test case files)

---

## References

- [CrewAI Documentation](https://docs.crewai.com) - Agent framework
- [A2A SDK Documentation](https://github.com/google/a2a) - Agent-to-Agent protocol
- [MCP Protocol](https://modelcontextprotocol.io) - Tool server protocol
- [Langfuse](https://langfuse.com) - Tracing and observability
