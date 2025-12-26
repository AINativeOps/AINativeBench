# Intelligent Recruitment Platform (A2A Architecture)

A recruitment workflow automation platform built with CrewAI multi-agent architecture and A2A (Agent-to-Agent) protocol.

## 🎯 Overview

This platform automates recruitment workflows using three specialized A2A agent servers that communicate asynchronously via HTTP and A2A protocol:

- **Job Requirements Analysis** - Analyzes job postings and defines evaluation criteria
- **Candidate Evaluation** - Multi-dimensional scoring and ranking
- **Interview Communication** - Prepares interview materials and email templates

## 🏗️ Architecture

### Architecture Diagram

```
┌─────────────────────────────────────────┐
│   Orchestrator (orchestrator.py)        │
│   - HTTP client                         │
│   - A2A JSONRPC 2.0 protocol            │
│   - Coordinates workflow                │
└────────────┬────────────────────────────┘
             │ HTTP + A2A Protocol
             ↓
┌─────────────────────────────────────────┐
│  Three A2A Agent Servers                │
│  - Job Analysis (port 10001)            │
│  - Candidate Evaluation (port 10002)    │
│  - Interview Communication (port 10003) │
└────────────┬────────────────────────────┘
             │ MCP Protocol
             ↓
┌─────────────────────────────────────────┐
│  MCP Server (port 8123)                 │
│  - 8 recruitment tools                  │
│  - Shared by all A2A servers            │
└─────────────────────────────────────────┘
```

### Workflow Stages

1. **Job Analysis** → Extract requirements and define evaluation criteria
2. **Candidate Evaluation** → Score and rank candidates asynchronously
3. **Interview Communication** → Generate interview questions and email templates

## 🚀 Quick Start

### Prerequisites

```bash
# Install uv (recommended)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install dependencies
uv sync
```

### Configure Environment

```bash
# Copy example env file
cp .env.example .env

# Edit .env and set your API keys
# Required: OPENAI_API_KEY
# Optional: BOCHA_API_KEY (for web search)
```

### Run Complete Workflow

**Option 1: Automated Testing (Recommended)**
```bash
# Run all test cases with logging
python test.py --log

# Run without logging (output to console)
python test.py
```

**Option 2: Manual Execution**
```bash
# Terminal 1: Start MCP Server
uv run mcp_server

# Terminal 2: Start Job Analysis Server
uv run job_analysis_server

# Terminal 3: Start Candidate Evaluation Server
uv run candidate_evaluation_server

# Terminal 4: Start Interview Communication Server
uv run interview_communication_server

# Terminal 5: Run Orchestrator
uv run recruitment_orchestrator case_fullstack_001
```

## 📁 Project Structure

```
intelligent_recruitment_platform-A2A/
├── src/
│   ├── a2a_servers/              # A2A Microservices
│   │   ├── job_analysis_server/
│   │   │   ├── __main__.py           # Server startup (Layer 1)
│   │   │   ├── agent_executor.py     # A2A protocol bridge (Layer 2)
│   │   │   ├── agent.py              # Agent wrapper (Layer 3)
│   │   │   ├── job_analysis_crew.py  # CrewAI Crew
│   │   │   └── config/               # Agent & Task configs
│   │   ├── candidate_evaluation_server/
│   │   └── interview_communication_server/
│   │
│   ├── orchestrator/             # Workflow Coordinator
│   │   └── orchestrator.py          # Async A2A orchestration
│   │
│   ├── shared/                   # Shared Modules
│   │   ├── types.py                 # Pydantic models
│   │   └── server_config.py         # Port management
│   │
│   └── tools/                    # MCP Tools
│       └── mcp_server.py            # 8 recruitment tools
│
├── test_cases/                   # Test Cases
│   ├── case_fullstack_001/
│   │   ├── job.json
│   │   └── candidates.json
│   ├── case_frontend_002/
│   └── case_backend_003/
│
├── test_results/                 # Output Directory
│   └── run_YYYYMMDD_HHMMSS/
│       ├── reports/
│       │   ├── 1_job_requirements_analysis.md
│       │   ├── 2_candidate_evaluation_report.md
│       │   ├── 3_interview_materials.md
│       │   └── recruitment_report.md
│       └── metadata.json
│
├── test.py                       # Automated test script
├── pyproject.toml               # Project config
└── .env                         # Environment variables
```

## 🔧 Core Components

### 1. MCP Server (`src/tools/mcp_server.py`)

Provides 8 shared recruitment tools to all A2A agent servers via MCP protocol.

**Start Server:**
```bash
uv run mcp_server
```

**What it does:**
- Finds available port starting from 8123
- Automatically updates `MCP_SERVER_URL` in `.env`
- Exposes 8 recruitment tools via HTTP/SSE endpoint
- Runs continuously until manually stopped

**Command Options:**
```bash
uv run mcp_server                  # Start with auto-port detection
uv run mcp_server --port 8200      # Use custom port
uv run mcp_server --host 0.0.0.0   # Bind to all interfaces
uv run mcp_server --no-update-env  # Don't update .env file
```

### 2. A2A Agent Servers

Three independent HTTP servers that expose CrewAI crews via A2A protocol.

**Start Individual Servers:**
```bash
# Job Analysis Server (port 10001)
uv run job_analysis_server

# Candidate Evaluation Server (port 10002)
uv run candidate_evaluation_server

# Interview Communication Server (port 10003)
uv run interview_communication_server
```

**What each server does:**
- Exposes an A2A-compliant HTTP endpoint
- Provides Agent Card at `/.well-known/agent-card.json`
- Accepts JSONRPC 2.0 requests via A2A protocol
- Executes CrewAI crew and returns results
- Connects to MCP server for tool access

**Command Options:**
```bash
--host TEXT      # Host address (default: localhost)
--port INTEGER   # Port number (default: auto-detect)
--no-update-env  # Don't update .env file
```

### 3. Orchestrator (`src/orchestrator/orchestrator.py`)

Coordinates the workflow by calling A2A servers via HTTP.

**Run Orchestrator:**
```bash
# Run specific test case
uv run recruitment_orchestrator case_fullstack_001

# Test case must exist in test_cases/ directory
uv run recruitment_orchestrator <test_case_name>
```

**What it does:**
1. Loads test case from `test_cases/<test_case_name>/`
   - Reads `job.json` (job description)
   - Reads `candidates.json` (candidate pool)
2. Calls Job Analysis Server via HTTP + A2A protocol
   - Sends JSONRPC 2.0 request
   - Waits for analysis result
3. Calls Candidate Evaluation Server
   - Evaluates all candidates
   - Receives rankings
4. Calls Interview Communication Server
   - Generates interview materials
   - Creates email templates
5. Saves results to `test_results/run_YYYYMMDD_HHMMSS/`

**Prerequisites:**
- MCP server must be running
- All 3 A2A servers must be running
- Valid test case in `test_cases/` directory

**Retry Mechanism:**
- Automatically retries on crew failure
- Default: 2 retries (configurable via `MAX_CREW_RETRIES`)

### 4. Automated Testing (`test.py`)

Automated test runner that manages all servers and executes test cases sequentially.

**Usage:**
```bash
# Run all test cases with logging
python test.py --log

# Run without logging (faster, less disk usage)
python test.py
```

**What it does:**
1. **Environment Validation**
   - Checks if `OPENAI_API_KEY` is set
   - Validates `.env` configuration

2. **Port Cleanup**
   - Kills processes using ports 8123, 10001-10003
   - Ensures clean startup

3. **Service Management**
   - Starts MCP server
   - Waits 24 seconds for MCP initialization
   - Starts 3 A2A servers
   - Waits 30 seconds for A2A servers initialization

4. **Test Execution**
   - Discovers all test cases in `test_cases/` directory
   - Executes each case via orchestrator
   - 30-second interval between tests
   - Tracks success/failure status

5. **Cleanup**
   - Stops all servers after tests
   - Displays test summary

**Log Output** (with `--log` flag):
```
logs/test_run_YYYYMMDD_HHMMSS/
├── mcp_server.log                      # MCP server output
├── job_analysis_server.log             # Job analysis server output
├── candidate_evaluation_server.log     # Candidate evaluation server output
├── interview_communication_server.log  # Interview communication server output
└── orchestrator_<test_case>.log        # Each test case output
```

**Test Results:**
```
test_results/
├── run_20240101_120000/
├── run_20240101_120530/
└── run_20240101_121100/
```

## 📊 Test Cases

Test cases are located in `test_cases/` directory. Each test case contains:

- **job.json** - Job description and requirements
- **candidates.json** - Candidate pool data

### Available Test Cases

- `case_fullstack_001` - Senior Full Stack Developer
- `case_frontend_002` - Frontend Engineer
- `case_backend_003` - Backend Engineer

### Creating New Test Cases

1. Create a directory: `test_cases/case_name/`
2. Add `job.json` with job details
3. Add `candidates.json` with candidate data

## 🛠️ MCP Tools

The MCP server provides 8 specialized recruitment tools:

| Tool | Purpose |
|------|---------|
| `unified_web_search` | Web search for market research and job data |
| `candidate_profile_analyzer` | Analyze candidate profiles and extract key information |
| `multi_dimensional_candidate_evaluator` | Multi-dimensional candidate evaluation |
| `candidate_scoring_and_ranking_system` | Score and rank candidates systematically |
| `intelligent_job_matching_engine` | Match candidates to job requirements |
| `comprehensive_interview_material_generator` | Generate interview questions and frameworks |
| `email_template_generator` | Generate professional email templates |
| `personalized_email_communication_system` | Create personalized candidate communications |

## 📈 Output Reports

Each workflow execution generates:

1. **1_job_requirements_analysis.md** - Analyzed job requirements and evaluation criteria
2. **2_candidate_evaluation_report.md** - Candidate scores, rankings, and match analysis
3. **3_interview_materials.md** - Customized interview questions and frameworks
4. **recruitment_report.md** - Comprehensive campaign overview
5. **metadata.json** - Execution metadata

## ⚙️ Configuration

### Environment Variables

```bash
# OpenAI Configuration (Required)
OPENAI_API_KEY=your_key_here
OPENAI_API_BASE=https://api.openai.com/v1
MODEL_NAME=gpt-4o-mini

# MCP Server (Auto-configured)
MCP_SERVER_URL=http://127.0.0.1:8123/sse

# A2A Services (Auto-configured)
JOB_ANALYSIS_SERVER_URL=http://localhost:10001
CANDIDATE_EVALUATION_SERVER_URL=http://localhost:10002
INTERVIEW_COMMUNICATION_SERVER_URL=http://localhost:10003

# Optional: Web Search
BOCHA_API_KEY=your_bocha_key_here

# Optional: Langfuse Tracing
LANGFUSE_SECRET_KEY=
LANGFUSE_PUBLIC_KEY=
LANGFUSE_HOST=http://localhost:3001
```

### Service Ports

| Service | Default Port | Environment Variable |
|---------|-------------|---------------------|
| MCP Server | 8123 | `MCP_SERVER_URL` |
| Job Analysis | 10001 | `JOB_ANALYSIS_SERVER_URL` |
| Candidate Evaluation | 10002 | `CANDIDATE_EVALUATION_SERVER_URL` |
| Interview Communication | 10003 | `INTERVIEW_COMMUNICATION_SERVER_URL` |

**Note**: Servers automatically detect port conflicts and use alternative ports if defaults are occupied.

## 🔍 Troubleshooting

### MCP Server Issues

```bash
# Check if MCP Server is running
lsof -i :8123

# Verify MCP_SERVER_URL in .env
grep MCP_SERVER_URL .env
```

### Port Conflicts

Servers automatically find available ports. Check logs for actual port used.

### API Issues

- Verify `OPENAI_API_KEY` is set correctly
- Check API key validity and quota
- Ensure MCP Server is running before starting A2A servers

## 📋 Features

- **A2A Microservices Architecture** - Independent HTTP services communicating via A2A protocol
- **Asynchronous Processing** - Concurrent execution via HTTP requests
- **MCP Tool Integration** - 8 specialized recruitment tools shared across all agents
- **Automated Service Management** - Batch execution with automatic server startup/shutdown
- **Structured Reports** - Markdown reports for each workflow stage
- **Retry Mechanism** - Automatic retry on crew failure
- **Distributed Tracing** - Optional OpenTelemetry + Langfuse integration for observability

## 📝 Development Guide

### Adding New A2A Services

1. Create service directory:
   ```bash
   mkdir -p src/a2a_servers/new_service/config
   ```

2. Implement three-layer architecture:
   
   **Layer 1: Server Entry Point (`__main__.py`)**
   ```python
   from a2a.server.apps import A2AStarletteApplication
   from a2a.types import AgentCard
   
   def main():
       agent_card = AgentCard(name="New Service Agent", ...)
       request_handler = DefaultRequestHandler(agent_executor=NewExecutor())
       server = A2AStarletteApplication(agent_card, request_handler)
       app = server.build()
       uvicorn.run(app, host=host, port=port)
   ```
   
   **Layer 2: A2A Protocol Bridge (`agent_executor.py`)**
   ```python
   from a2a.server.agent_executors import BaseAgentExecutor
   
   class NewExecutor(BaseAgentExecutor):
       async def execute(self, request):
           # Extract data, call agent, return result
           pass
   ```
   
   **Layer 3: Agent Wrapper (`agent.py`)**
   ```python
   class NewAgent:
       def execute(self, inputs):
           # Execute CrewAI crew
           return result
   ```

3. Create crew definition (`new_service_crew.py`) and config files

4. Update `pyproject.toml`:
   ```toml
   [project.scripts]
   new_service_server = "a2a_servers.new_service.__main__:main"
   ```

5. Update `test.py` SERVICES configuration

### Extending Orchestrator

Modify `src/orchestrator/orchestrator.py`:
1. Add new A2A server call in `_run_workflow()` method
2. Update `_call_a2a_server()` with new server URL
3. Save additional reports in `save_results()` method

## 📚 Documentation

- **TEMPLATE-README-zh.md** - Template project explanation (Chinese)
- **Migration guides** - Available in original recruitment platform repo

## 🤝 Contributing

This project is migrated from the original intelligent recruitment platform. For contributions:

1. Maintain the three-layer A2A architecture
2. Follow existing code patterns
3. Update tests and documentation
4. Ensure backward compatibility

## 📄 License

MIT License

## 🆘 Support

For issues or questions:
- Check logs in `test_results/` and `logs/` directories
- Verify all services are running
- Ensure environment variables are correctly set
- Review MCP Server connectivity

---

**Status**: ✅ Production Ready  
**Version**: 1.0.0  
**Last Updated**: 2025-01-16
