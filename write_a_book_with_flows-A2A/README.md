# AI-Powered Book Writing Automation

Automated book writing system using **A2A (Agent-to-Agent)** architecture with specialized CrewAI agents. The system distributes book generation tasks across independent HTTP services, coordinating outline planning, concurrent chapter writing, and editorial review.

> **Use Case**: Generate research-based books through a multi-agent workflow with automatic quality assurance.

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

**Service Architecture:**
```
┌─────────────────────────────────────────────────┐
│  Orchestrator (book_orchestrator)               │
│  - Workflow coordination                        │
│  - Manages book generation pipeline             │
│  - Handles concurrent chapter writing           │
└───────────┬─────────────────────────────────────┘
            │ HTTP + A2A Protocol
            ↓
┌───────────┴─────────────────────────────────────┐
│                                                  │
│  ┌────────────┐  ┌─────────────┐  ┌──────────┐ │
│  │ Outline    │  │  Chapter    │  │  Book    │ │
│  │ Generator  │  │  Writer     │  │ Reviewer │ │
│  │  :10001    │  │   :10002    │  │  :10003  │ │
│  └────────────┘  └─────────────┘  └──────────┘ │
│                                                  │
│  ┌────────────────────────────────────────────┐ │
│  │  MCP Tool Server (auto: 8150+)            │ │
│  │  - Web search (bocha_websearch_tool)       │ │
│  │  - Keyword extraction                      │ │
│  │  - Quality analysis tools                  │ │
│  └────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────┘
```

**Book Generation Workflow:**
1. **Outline Generator** - Researches topic and creates 4-8 chapter structure
2. **Chapter Writer** - Writes chapters concurrently (batched for reliability)
3. **Book Reviewer** - Performs quality assurance and generates review report
4. **Save Results** - Outputs complete book, metadata, and trace data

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

# Auto-configured by servers during startup (no manual edit needed)
MCP_SERVER_URL=http://127.0.0.1:8150/sse  # MCP server auto-detects free port
OUTLINE_GENERATOR_URL=http://localhost:10001
CHAPTER_WRITER_URL=http://localhost:10002
BOOK_REVIEWER_URL=http://localhost:10003

# Optional: Langfuse tracing
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_HOST=http://localhost:3001
```

## Usage Guide

### Quick Start

**Run automated tests with all 5 test cases:**
```bash
python test.py
```

**Enable logging (save all server outputs):**
```bash
python test.py --log
```

This will:
1. Clean up any residual processes
2. Start all 4 servers (MCP, Outline, Chapter, Reviewer)
3. Run each test case sequentially
4. Generate books in `test_results/`
5. Show pass/fail summary
6. Stop all servers gracefully

### test.py - Automated Testing Framework

`test.py` is the primary entry point for running the complete book generation pipeline.

**What it does:**
1. **Pre-flight checks**: Validates `.env` configuration and required API keys
2. **Port cleanup**: Terminates any residual processes on required ports (8150+, 10001-10003)
3. **Service startup**: Launches all 4 servers (MCP, Outline, Chapter, Reviewer) in background
4. **Service verification**: Confirms each server is responding on its assigned port
5. **Test execution**: Runs each test case through the orchestrator sequentially
6. **Result collection**: Saves generated books to `test_results/run_YYYYMMDD_HHMMSS/`
7. **Cleanup**: Gracefully terminates all services after completion

**Command Line Options:**
```bash
# Run all tests (outputs to terminal)
python test.py

# Enable logging (saves all server outputs to logs/)
python test.py --log
python test.py -l  # Short form
```

**How it works:**
- Spawns each server as a subprocess using `uv run <server_name>`
- Monitors process health and port availability
- Passes `--no-update-env` flag to prevent port conflicts during startup
- Sets 4-hour timeout per test case to handle long-running generation tasks
- Logs can be inspected at `logs/test_run_YYYYMMDD_HHMMSS/` when `--log` is enabled

**Test Cases** (in `test_cases/`):
- `ai_trends_2024.json` - 7-chapter book on AI trends
- `blockchain_basics.json` - 7-chapter blockchain guide
- `climate_tech.json` - 8-chapter climate technology book
- `python_web_dev.json` - 8-chapter Python web development guide
- `remote_work.json` - 8-chapter remote work best practices

**Test case format:**
```json
{
  "topic": "Book subject",
  "goal": "Target audience and objectives",
  "title": "Book Title"
}
```

### Individual Components

For development or debugging, run components separately.

#### 1. MCP Tool Server

Provides reusable tools to all agents via Model Context Protocol (MCP) using Server-Sent Events (SSE).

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

#### 2. Outline Generator

Creates structured book outlines with 4-8 chapters.

**Start:**
```bash
uv run outline_server
```

**Capabilities:**
- Topic research using web search
- Chapter structure planning
- Description generation for each chapter
- Output: JSON with chapter titles and descriptions

**Default**: Port 10001

#### 3. Chapter Writer

Writes detailed chapters based on outline.

**Start:**
```bash
uv run chapter_server
```

**Capabilities:**
- In-depth research for each chapter
- Content generation (target: ~3000 words/chapter)
- Supports concurrent execution
- Uses MCP tools for research and analysis

**Default**: Port 10002

#### 4. Book Reviewer

Performs editorial review and quality assurance.

**Start:**
```bash
uv run reviewer_server
```

**Capabilities:**
- Markdown structure validation
- Word count verification
- Quality assessment per chapter
- Content consistency checking
- Generates comprehensive review report

**Default**: Port 10003

#### 5. Orchestrator

Coordinates the complete workflow by making HTTP requests to A2A servers.

**Run with test case:**
```bash
uv run book_orchestrator <test_case_name>

# Example
uv run book_orchestrator ai_trends_2024
```

**Execution flow:**
1. **Load test case**: Reads `test_cases/<test_case_name>.json` (topic, goal, title)
2. **Generate outline**: POST to Outline Generator with topic and goal
3. **Write chapters**: POST to Chapter Writer for each chapter (batched, default 4 at a time)
4. **Review book**: POST complete manuscript to Book Reviewer
5. **Save results**: Writes book, chapters, and metadata to `test_results/run_YYYYMMDD_HHMMSS/`
6. **Trace generation**: Exports Langfuse trace if configured

**Configuration:**
- Reads server URLs from `.env` (set by servers during startup)
- 20-minute timeout per HTTP request (handles long-running LLM operations)
- Automatic retry on crew failures (max 2 retries via `MAX_CREW_RETRIES`)

**Prerequisites**: All 4 servers must be running before orchestrator starts.

## Project Structure

```
write_a_book_with_flows-A2A/
├── src/
│   ├── a2a_servers/              # A2A agent servers
│   │   ├── outline_generator/    # Outline planning agent
│   │   │   ├── __main__.py       # Server entry point
│   │   │   ├── agent.py          # Agent wrapper
│   │   │   ├── agent_executor.py # A2A task handler
│   │   │   └── outline_generator.py  # CrewAI crew definition
│   │   ├── chapter_writer/       # Chapter writing agent
│   │   └── book_reviewer/        # Editorial review agent
│   │
│   ├── orchestrator/             # Workflow coordinator
│   │   └── orchestrator.py       # Main orchestration logic
│   │
│   ├── shared/                   # Shared utilities
│   │   ├── types.py              # Pydantic data models
│   │   └── server_config.py      # Port management helpers
│   │
│   └── tools/                    # MCP tool server
│       └── mcp_server.py         # Tool definitions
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
│       └── langfuse_trace.json   # Execution trace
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

**Outline Generator** (`outline_server`):
1. Receives topic and goal from orchestrator
2. Uses `bocha_websearch_tool` to research the topic
3. Uses `extract_keywords` to identify key themes
4. CrewAI agents plan chapter structure
5. Returns JSON with 4-8 chapters (title + description each)

**Agents:**
- Expert Research Agent - Web research
- Strategic Book Structure Architect - Outline planning

### Step 2: Chapter Writing (Concurrent)

**Chapter Writer** (`chapter_server`):
1. Receives chapter outline (title + description)
2. Researches specific chapter topic
3. Generates detailed content (~3000 words target)
4. Returns formatted Markdown

**Execution:**
- Batched concurrency (default: 4 chapters at a time)
- Automatic retry on failure
- Each chapter processed independently

**Agents:**
- Specialized Chapter Research Agent - Deep research
- Professional Chapter Content Writer - Content generation

### Step 3: Book Review

**Book Reviewer** (`reviewer_server`):
1. Receives complete book (all chapters)
2. Validates markdown structure for each chapter
3. Checks word counts
4. Analyzes chapter quality
5. Assesses content consistency
6. Generates comprehensive review report

**Agents:**
- Senior Book Editor - Quality assurance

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
lsof -i :8150 -i :10001 -i :10002 -i :10003
```

**Kill specific process:**
```bash
pkill -f mcp_server
pkill -f outline_server
pkill -f chapter_server
pkill -f reviewer_server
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
├── outline_server.log          # Outline generation logs
├── chapter_server.log          # Chapter writing logs  
├── reviewer_server.log         # Book review logs
└── orchestrator_<test>.log     # Orchestrator execution per test
```

## References

- [CrewAI Documentation](https://docs.crewai.com) - Multi-agent framework
- [A2A SDK Documentation](https://github.com/google/a2a) - Agent-to-Agent protocol
- [MCP Protocol](https://modelcontextprotocol.io) - Tool server protocol
- [Langfuse](https://langfuse.com) - LLM tracing and observability
- [Bocha API](https://api.bochaai.com) - Web search API

---

**Project Status**: Production-ready automated book writing system with A2A architecture, concurrent processing, and comprehensive quality assurance.
