# AI-Powered Book Writing with CrewAI + MCP

Automated book writing system using **CrewAI** with **Model Context Protocol (MCP)** for shared tool access. Directly orchestrates specialized CrewAI crews to generate complete books with research, writing, and quality review.

> **Architecture**: Single-process orchestration with MCP tool server providing unified tool access to all CrewAI crews.

## Table of Contents

- [Architecture Overview](#architecture-overview)
- [Installation](#installation)
- [Usage Guide](#usage-guide)
- [Project Structure](#project-structure)
- [How It Works](#how-it-works)
- [Output](#output)
- [Troubleshooting](#troubleshooting)
- [References](#references)

## Quick Start

```bash
# 1. Install dependencies
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync

# 2. Configure
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY and BOCHA_API_KEY

# 3. Run automated test
python test.py
```

## Architecture Overview

The system consists of four specialized components communicating via HTTP/A2A protocol:

**System Architecture:**
```
┌──────────────────────────────────────────────┐
│  Orchestrator (book_orchestrator)            │
│  - Direct crew execution                     │
│  - Sequential workflow management            │
│  - Concurrent chapter writing                │
└────────────────┬─────────────────────────────┘
                 │ Direct Python calls
                 ↓
      ┌──────────┴─────────────┐
      │   CrewAI Crews         │
      │  (in-process)          │
      │  ┌──────────────────┐  │
      │  │ Outline Generator│  │
      │  │ Chapter Writer   │  │
      │  │ Book Reviewer    │  │
      │  └──────────────────┘  │
      └──────────┬─────────────┘
                 │ MCP SSE Protocol
                 ↓
      ┌──────────────────────┐
      │  MCP Tool Server     │
      │  (:8150)             │
      │  - Web search        │
      │  - Text analysis     │
      │  - Quality tools     │
      └──────────────────────┘
```

**Book Generation Workflow:**
1. **Outline Generator Crew** - Researches topic and creates 4-8 chapter structure using MCP tools
2. **Chapter Writer Crew** - Writes chapters concurrently (batched) using MCP research tools
3. **Book Reviewer Crew** - Performs quality assurance using MCP analysis tools
4. **Save Results** - Outputs complete book and metadata to timestamped directory

## Installation

### Requirements

- **Python**: >=3.10, <3.14
- **Package Manager**: `uv` (recommended)
- **API Keys**: 
  - OpenAI API key (required)
  - Bocha API key (optional, for web search)
- **Optional**: Langfuse instance for tracing

### Setup Steps

**1. Install uv package manager:**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**2. Clone and install dependencies:**
```bash
cd write_a_book_with_flows-A2A
uv sync
```

**3. Configure environment:**
```bash
cp .env.example .env
```

Edit `.env`:
```bash
# Required
OPENAI_API_KEY=sk-your-key-here
OPENAI_API_BASE=https://api.openai.com/v1
MODEL_NAME=gpt-4o-mini

# Optional: Web search capability
BOCHA_API_KEY=sk-your-bocha-key

# Auto-configured by MCP server during startup (no manual edit needed)
MCP_SERVER_URL=http://127.0.0.1:8150/sse  # MCP auto-detects free port

# Optional: Langfuse tracing
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_HOST=http://localhost:3001
```

## Usage Guide

### Quick Start: test.py

`test.py` is the main entry point for automated testing and execution.

**Run all test cases:**
```bash
python test.py

# Enable logging (save all outputs)
python test.py --log
python test.py -l  # Short form
```

**Execution flow:**
1. **Pre-flight checks**: Validates `.env` configuration
2. **Port cleanup**: Terminates residual MCP server processes
3. **MCP startup**: Launches MCP tool server (port 8150+)
4. **Test execution**: Runs orchestrator for each test case in `test_cases/`
5. **Result collection**: Saves generated books to `test_results/run_YYYYMMDD_HHMMSS/`
6. **Cleanup**: Stops MCP server gracefully

**Technical details:**
- Spawns MCP server as subprocess using `uv run mcp_server`
- Passes `--no-update-env` flag to prevent port conflicts
- Sets 4-hour timeout per test case for long-running generation
- Logs saved to `logs/test_run_YYYYMMDD_HHMMSS/` when `--log` enabled

---

### Manual Mode: Individual Components

For development or debugging, run components separately.

#### 1. MCP Tool Server: mcp_server.py

Provides reusable tools to all CrewAI crews via Model Context Protocol using Server-Sent Events (SSE).

**Start:**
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

**When to use**: Must be running before starting orchestrator.

#### 2. Orchestrator: book_orchestrator

Coordinates the complete workflow.

**Run with test case:**
```bash
uv run book_orchestrator ai_trends_2024
```

**What it does:**
1. Loads test case (topic, goal, title) from `test_cases/<name>.json`
2. Calls Outline Generator Crew (in-process)
3. Calls Chapter Writer Crew for all chapters (batched, concurrent)
4. Calls Book Reviewer Crew (in-process)
5. Saves complete book, chapters, and metadata to `test_results/run_*/`
6. Retrieves and saves Langfuse trace (if enabled)

**Prerequisites**: MCP server must be running.

**Note**: This project does not include a `main.py`. Use `python test.py` for automated testing or `uv run book_orchestrator <test_case>` for manual execution.

## Project Structure

```
write_a_book_with_flows-MCP/
├── src/
│   ├── crews/                    # CrewAI crew definitions
│   │   ├── outline_generator/    # Outline planning crew
│   │   │   ├── outline_generator.py  # Crew definition
│   │   │   └── config/           # Agent & task YAML configs
│   │   ├── chapter_writer/       # Chapter writing crew
│   │   │   ├── chapter_writer_crew.py
│   │   │   └── config/
│   │   └── book_reviewer/        # Editorial review crew
│   │       ├── review_book_crew.py
│   │       └── config/
│   │
│   ├── orchestrator/             # Workflow coordinator
│   │   └── orchestrator.py       # Direct crew invocation logic
│   │
│   ├── shared/                   # Shared utilities
│   │   ├── types.py              # Pydantic data models
│   │   └── server_config.py      # Port management helpers
│   │
│   └── tools/                    # MCP tool server
│       └── mcp_server.py         # Tool definitions (FastMCP)
│
├── test_cases/                   # Test inputs
│   ├── ai_trends_2024.json
│   ├── blockchain_basics.json
│   ├── climate_tech.json
│   ├── python_web_dev.json
│   └── remote_work.json
│
├── test_results/                 # Generated books
│   └── run_YYYYMMDD_HHMMSS/      # Per-run output
│       ├── <Book_Title>.md       # Complete book
│       ├── metadata.json         # Book statistics
│       ├── chapters/             # Individual chapters
│       └── langfuse_trace.json   # Execution trace (if enabled)
│   └── .current_run_id           # Current run ID (for MCP server)
│
├── logs/                         # Optional server logs
│   └── test_run_YYYYMMDD_HHMMSS/
│
├── test.py                       # Main test automation
├── pyproject.toml                # Project configuration
├── .env.example                  # Environment template
└── README.md                     # This file
```

## How It Works

### Step 1: Outline Generation

**Outline Generator Crew**:
1. Orchestrator calls crew directly with topic and goal
2. Crew uses `bocha_websearch_tool` (via MCP) to research the topic
3. Crew uses `extract_keywords` (via MCP) to identify key themes
4. CrewAI agents plan chapter structure
5. Returns BookOutline object with 4-8 chapters (title + description each)

**Agents:**
- Expert Research Agent - Web research
- Strategic Book Structure Architect - Outline planning

**Tools**: Accessed via MCPServerAdapter connecting to MCP server

### Step 2: Chapter Writing (Concurrent)

**Chapter Writer Crew**:
1. Orchestrator calls crew multiple times (once per chapter)
2. Crew receives chapter outline (title + description)
3. Researches specific chapter topic using MCP tools
4. Generates detailed content (~3000 words target)
5. Returns formatted Markdown

**Execution:**
- Batched concurrency using `asyncio.gather()` (default: 4 chapters at a time)
- Automatic retry on crew failure (up to 2 retries)
- Each chapter processed independently
- All crews share same MCP server connection

**Agents:**
- Specialized Chapter Research Agent - Deep research
- Professional Chapter Content Writer - Content generation

**Tools**: Accessed via MCPServerAdapter connecting to MCP server

### Step 3: Book Review

**Book Reviewer Crew**:
1. Orchestrator calls crew with complete book (all chapters)
2. Crew validates markdown structure for each chapter using MCP tools
3. Checks word counts using MCP tools
4. Analyzes chapter quality using MCP tools
5. Assesses content consistency using MCP tools
6. Generates comprehensive review report

**Agents:**
- Senior Book Editor - Quality assurance

**Tools**: Accessed via MCPServerAdapter connecting to MCP server

### Step 4: Save Results

**Orchestrator** saves:
- Complete book (`<Title>.md`)
- Individual chapters (`chapters/01_Chapter_Name.md`, etc.)
- Metadata JSON (statistics, outline, review)
- Langfuse trace (if configured)

## Output

Each execution creates a timestamped directory:

```
test_results/run_YYYYMMDD_HHMMSS/
├── The_Remote_Work_Revolution.md   # Complete book
├── metadata.json                   # Statistics and metadata
├── chapters/                       # Individual chapters
│   ├── 01_Introduction.md
│   ├── 02_Building_Home_Office.md
│   └── ...
└── langfuse_trace.json             # Execution trace (optional)
```

**metadata.json contains:**
- Run information (ID, timestamps, test case name)
- Book information (title, topic, goal)
- Statistics (chapter count, word counts, averages)
- Complete outline
- Review feedback

**Example book output:**
- 7-8 chapters
- ~8,000-10,000 total words
- ~1,200 words average per chapter
- Structured Markdown with headings, lists, examples

## Troubleshooting

### Port Conflicts

**Check port usage:**
```bash
lsof -i :8150
```

**Kill specific process:**
```bash
pkill -f mcp_server
```

**Or use test.py (automatic cleanup):**
```bash
python test.py  # Cleans up ports automatically
```

### Service Startup Failures

**Check configuration:**
- Verify `.env` exists with valid `OPENAI_API_KEY`
- Python version: `python3 --version` (must be 3.10-3.13)
- Install dependencies: `uv sync`

**Check logs:**
- Each server outputs to terminal
- Use `python test.py --log` to save logs to files

### Test Execution Errors

**Check results:**
```bash
cat test_results/run_*/metadata.json
```

**Common issues:**
- Missing API keys (OpenAI required, Bocha optional)
- API rate limits
- Network timeouts (increase timeout in orchestrator)
- Invalid test case JSON

### Logging for Debugging

**Enable detailed logging:**
```bash
python test.py --log
```

**Logs saved to:**
```
logs/test_run_YYYYMMDD_HHMMSS/
├── mcp_server.log              # MCP tool server output
└── orchestrator_<test>.log     # Orchestrator execution per test (includes all crew logs)
```

## References

- [CrewAI Documentation](https://docs.crewai.com) - Multi-agent framework
- [A2A SDK Documentation](https://github.com/google/a2a) - Agent-to-Agent protocol
- [MCP Protocol](https://modelcontextprotocol.io) - Tool server protocol
- [Langfuse](https://langfuse.com) - LLM tracing and observability
- [Bocha API](https://api.bochaai.com) - Web search API

---

**Project Status**: Production-ready automated book writing system with CrewAI + MCP architecture, direct crew invocation, concurrent processing, and comprehensive quality assurance.
