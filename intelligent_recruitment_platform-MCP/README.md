# Intelligent Recruitment Platform (MCP Architecture)

A recruitment workflow automation platform built with CrewAI multi-agent framework and MCP (Model Context Protocol) for tool sharing.

## 🎯 Overview

This platform automates recruitment workflows using three specialized CrewAI crews that share tools via MCP protocol:

- **Job Requirements Analysis** - Analyzes job postings and defines evaluation criteria
- **Candidate Evaluation** - Multi-dimensional scoring and ranking
- **Interview Communication** - Prepares interview materials and email templates

## 🏗️ Architecture

### Architecture Diagram

```
┌─────────────────────────────────────┐
│   Orchestrator (orchestrator.py)    │
│   - Loads test cases                │
│   - Coordinates workflow execution  │
│   - Manages retry logic             │
│   - Saves results                   │
└──────────────┬──────────────────────┘
               │ Direct Python Calls
               ↓
┌──────────────────────────────────────┐
│  Three CrewAI Crews                  │
│  - Job Analysis Crew                 │
│  - Candidate Evaluation Crew         │
│  - Interview Communication Crew      │
└──────────────┬───────────────────────┘
               │ MCP Protocol
               ↓
┌──────────────────────────────────────┐
│  MCP Server (mcp_server.py)          │
│  Port: 8150 (auto-detect)            │
│  Tools: 5 specialized functions      │
└──────────────────────────────────────┘
```

### Workflow Stages

1. **Job Analysis** → Extract requirements and define evaluation criteria
2. **Candidate Evaluation** → Score and rank candidates against criteria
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

# Terminal 2: Run specific test case
uv run recruitment_orchestrator case_001
```

## 📁 Project Structure

```
intelligent_recruitment_platform-MCP/
├── src/
│   ├── crews/                    # CrewAI Crews
│   │   ├── job_analysis_server/
│   │   │   ├── job_analysis_crew.py  # Job analysis crew
│   │   │   └── config/               # Agent & task configs
│   │   ├── candidate_evaluation_server/
│   │   │   ├── candidate_evaluation_crew.py
│   │   │   └── config/
│   │   └── interview_communication_server/
│   │       ├── interview_communication_crew.py
│   │       └── config/
│   │
│   ├── orchestrator/             # Workflow Coordinator
│   │   └── orchestrator.py          # Direct crew orchestration
│   │
│   ├── shared/                   # Shared Modules
│   │   └── types.py                 # Pydantic models
│   │
│   └── tools/                    # MCP Tools
│       └── mcp_server.py            # MCP tool server (5 tools)
│
├── test_cases/                   # Test Cases
│   ├── case_001/
│   │   ├── job.json
│   │   └── candidates.json
│   ├── case_002/
│   ├── case_003/
│   └── case_004/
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

Provides shared recruitment tools via MCP protocol. All crews connect to this server to access tools.

**Start Server:**
```bash
uv run mcp_server
```

**What it does:**
- Finds available port starting from 8150
- Automatically updates `MCP_SERVER_URL` in `.env`
- Exposes 5 recruitment tools via HTTP/SSE endpoint
- Runs continuously until manually stopped

**Command Options:**
```bash
uv run mcp_server                  # Start with auto-port detection
uv run mcp_server --no-update-env  # Start without updating .env
```

**Output Example:**
```
🔍 Found available port: 8150
✅ Updated .env with MCP_SERVER_URL=http://127.0.0.1:8150/sse
🚀 Starting MCP server on 127.0.0.1:8150
📡 MCP endpoint: http://127.0.0.1:8150/sse
🔧 Exposing 5 optimized recruitment tools
```

### 2. Orchestrator (`src/orchestrator/orchestrator.py`)

Coordinates the three-stage recruitment workflow. Requires MCP server to be running.

**Run Orchestrator:**
```bash
# Run specific test case
uv run recruitment_orchestrator case_001

# Test case must exist in test_cases/ directory
uv run recruitment_orchestrator <test_case_name>
```

**What it does:**
1. Loads test case from `test_cases/<test_case_name>/`
   - Reads `job.json` (job description)
   - Reads `candidates.json` (candidate pool)
2. Executes Job Analysis Crew
   - Analyzes job requirements
   - Defines evaluation criteria
3. Executes Candidate Evaluation Crew
   - Evaluates all candidates
   - Generates rankings
4. Executes Interview Communication Crew
   - Creates interview materials
   - Generates email templates
5. Saves results to `test_results/run_YYYYMMDD_HHMMSS/`

**Retry Mechanism:**
- Automatically retries on crew failure
- Default: 2 retries (configurable via `MAX_CREW_RETRIES`)
- Logs retry attempts and final status

**Output Structure:**
```
test_results/run_YYYYMMDD_HHMMSS/
├── reports/
│   ├── 1_job_requirements_analysis.md
│   ├── 2_candidate_evaluation_report.md
│   ├── 3_interview_materials.md
│   └── recruitment_report.md
├── metadata.json
└── langfuse_trace.json (if Langfuse enabled)
```

### 3. Automated Testing (`test.py`)

Automated test runner that manages MCP server and executes test cases sequentially.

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
   - Kills any processes using port 8150
   - Ensures clean startup

3. **Service Management**
   - Starts MCP server automatically
   - Waits 24 seconds for server initialization
   - Restarts server every 15 tests (prevents memory issues)

4. **Test Execution**
   - Discovers all test cases in `test_cases/` directory
   - Executes each case via orchestrator
   - 30-second interval between tests
   - Tracks success/failure status

5. **Cleanup**
   - Stops MCP server after all tests
   - Displays test summary

**Log Output** (with `--log` flag):
```
logs/test_run_YYYYMMDD_HHMMSS/
├── mcp_server.log                     # MCP server output
└── orchestrator_<case_name>.log       # Each test case output
```

**Test Results:**
```
test_results/
├── run_20240101_120000/
├── run_20240101_120530/
└── run_20240101_121100/
```

## 📊 Test Cases

Test cases are located in `test_cases/` directory.

**Structure:**
```
test_cases/
└── case_001/
    ├── job.json          # Job description and requirements
    └── candidates.json   # Candidate pool data
```

**Available Test Cases:**
- `case_001`, `case_002`, `case_003`, `case_004`, etc.

**Creating New Test Cases:**
1. Create directory: `test_cases/case_name/`
2. Add `job.json` with job details
3. Add `candidates.json` with candidate data
4. Run: `uv run recruitment_orchestrator case_name`

## 🛠️ MCP Tools

The MCP server (`mcp_server.py`) provides 5 specialized recruitment tools:

| Tool | Purpose |
|------|---------|
| `unified_web_search` | Market research and job data |
| `candidate_profile_analyzer` | Profile analysis and job fit scoring |
| `candidate_evaluator_pro` | Comprehensive evaluation, scoring, and ranking |
| `comprehensive_interview_material_generator` | Interview question generation |
| `email_template_generator` | Email template generation |

### Tool Details

**1. unified_web_search**
- Performs web searches using Bocha API
- Supports: general, candidates, market_research
- Returns formatted results with summaries

**2. candidate_profile_analyzer**
- Analyzes candidate profiles
- Extracts: name, email, technical skills, experience
- Calculates job fit score

**3. candidate_evaluator_pro**
- Multi-dimensional evaluation
- Scores: technical (40%), experience (30%), cultural fit (30%)
- Automatic ranking and tier assignment (A/B/C/D)
- Generates comprehensive reports

**4. comprehensive_interview_material_generator**
- Generates stage-specific questions
- Stages: screening, technical, behavioral, final
- Provides evaluation criteria

**5. email_template_generator**
- Creates professional email templates
- Types: outreach, interview_invite, offer, rejection, follow_up
- Personalized with candidate/job details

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
TEMPERATURE=0.7
TOP_P=0.3

# MCP Server (Auto-configured by mcp_server.py)
MCP_SERVER_URL=http://127.0.0.1:8150/sse

# Optional: Web Search (for unified_web_search tool)
BOCHA_API_KEY=your_bocha_key_here

# Optional: Langfuse Tracing
LANGFUSE_SECRET_KEY=
LANGFUSE_PUBLIC_KEY=
LANGFUSE_HOST=http://localhost:3001

# Optional: Retry Configuration
MAX_CREW_RETRIES=2
```

### MCP Server Port

| Service | Default Port | Auto-detect |
|---------|-------------|-------------|
| MCP Server | 8150 | Yes |

**Note**: MCP server automatically detects port conflicts and uses the next available port.

## 🔍 Troubleshooting

### MCP Server Issues

```bash
# Check if MCP Server is running
lsof -i :8150

# Verify MCP_SERVER_URL in .env
grep MCP_SERVER_URL .env

# Kill existing MCP server
pkill -f mcp_server
```

### API Issues

- Verify `OPENAI_API_KEY` is set correctly
- Check API key validity and quota
- Ensure MCP Server is running before executing orchestrator
- For web search: verify `BOCHA_API_KEY` is set

### Common Issues

**"MCP Server connection failed"**
- Ensure MCP server is started: `uv run mcp_server`
- Check port availability: `lsof -i :8150`

**"No test cases found"**
- Verify test case directory exists: `test_cases/case_name/`
- Ensure both `job.json` and `candidates.json` are present

**"Tool execution failed"**
- Check MCP server logs for errors
- Verify all required API keys are set in `.env`

## 📋 Features

- **MCP Architecture** - Centralized tool server accessible to all crews
- **Direct Crew Execution** - Python-based coordination without HTTP overhead
- **5 Specialized Tools** - Web search, profile analysis, evaluation, interview prep, email templates
- **Automated Testing** - Batch execution with automatic server management
- **Structured Reports** - Markdown reports for each workflow stage
- **Retry Mechanism** - Automatic retry on crew failure
- **Distributed Tracing** - Optional Langfuse integration for observability

## 📝 Development Guide

### Adding New Crews

1. Create crew directory:
   ```bash
   mkdir -p src/crews/new_crew_name/config
   ```

2. Create crew class in `src/crews/new_crew_name/new_crew_name_crew.py`:
   ```python
   from crewai import Agent, Crew, Task
   from crewai.project import CrewBase, agent, crew, task
   from crewai_tools import MCPTool
   
   @CrewBase
   class NewCrewNameCrew:
       @agent
       def specialist_agent(self) -> Agent:
           # Define agent
           pass
       
       @task
       def specialist_task(self) -> Task:
           # Define task
           pass
       
       @crew
       def crew(self) -> Crew:
           return Crew(agents=[...], tasks=[...])
   ```

3. Create configuration files:
   - `config/agents.yaml` - Agent definitions
   - `config/tasks.yaml` - Task definitions

4. Update orchestrator in `src/orchestrator/orchestrator.py`:
   - Import the new crew class
   - Add execution method
   - Integrate into workflow

### Adding MCP Tools

Edit `src/tools/mcp_server.py`:

```python
@mcp.tool()
async def your_new_tool(param1: str, param2: int) -> str:
    """
    Tool description for LLM.
    
    Parameters:
    - param1: Description
    - param2: Description
    
    Returns:
    - Result description
    """
    # Implementation
    return result
```

Restart MCP server to load new tool.

### Extending Orchestrator

1. Add new workflow step in `_run_workflow()` method
2. Save additional reports in `save_results()` method
3. Update metadata structure if needed

## 🤝 Contributing

1. Maintain MCP architecture and crew-based design
2. Follow existing code patterns
3. Update tests and documentation
4. Test with `python test.py` before submitting

## 📄 License

MIT License

## 🆘 Support

For issues or questions:
- Check logs in `test_results/` and `logs/` directories
- Verify MCP server is running
- Ensure environment variables are correctly set in `.env`
- Review MCP server connectivity

---

**Architecture**: MCP-based CrewAI  
**Version**: 2.0.0
