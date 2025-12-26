# Intelligent Recruitment Platform (Multi-Framework A2A Architecture)

A recruitment workflow automation platform built with **multiple AI frameworks** (LangGraph, CrewAI, AutoGen) using A2A (Agent-to-Agent) protocol for inter-framework communication.

## 🎯 Overview

This platform demonstrates **multi-framework integration** by using three different AI agent frameworks that communicate asynchronously via A2A protocol:

- **Job Requirements Analysis** (LangGraph) - Graph-based reasoning for job analysis
- **Candidate Evaluation** (CrewAI) - Multi-agent collaboration for evaluation
- **Interview Communication** (AutoGen) - Conversational AI for interview materials

## 🏗️ Architecture

### Multi-Framework Architecture

```
┌─────────────────────────────────────────┐
│   Orchestrator (orchestrator.py)        │
│   - HTTP client                         │
│   - A2A JSONRPC 2.0 protocol            │
│   - Framework-agnostic coordination     │
└────────────┬────────────────────────────┘
             │ HTTP + A2A Protocol
             ↓
┌─────────────────────────────────────────┐
│  Three A2A Servers (Different Frameworks)│
│  ┌─────────────────────────────────┐   │
│  │ Job Analysis (port 10001)       │   │
│  │ Framework: LangGraph            │   │
│  └─────────────────────────────────┘   │
│  ┌─────────────────────────────────┐   │
│  │ Candidate Evaluation (10002)    │   │
│  │ Framework: CrewAI               │   │
│  └─────────────────────────────────┘   │
│  ┌─────────────────────────────────┐   │
│  │ Interview Communication (10003) │   │
│  │ Framework: AutoGen              │   │
│  └─────────────────────────────────┘   │
└────────────┬────────────────────────────┘
             │ MCP Protocol
             ↓
┌─────────────────────────────────────────┐
│  MCP Server (port 8123)                 │
│  - 8 recruitment tools                  │
│  - Shared by all frameworks             │
└─────────────────────────────────────────┘
```

### Workflow Stages

1. **Job Analysis (LangGraph)** → Graph-based workflow for requirement extraction
2. **Candidate Evaluation (CrewAI)** → Multi-agent scoring and ranking
3. **Interview Communication (AutoGen)** → Conversational generation of materials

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

```bash
# 1. Start all services (automated)
python test.py --log

# OR manually:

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
intelligent_recruitment_platform-A2A_mix/
├── src/
│   ├── a2a_servers/              # A2A Servers (Multi-Framework)
│   │   ├── job_analysis_server/  # LangGraph-based server
│   │   │   ├── __main__.py           # Server startup (Layer 1)
│   │   │   ├── agent_executor.py     # A2A protocol bridge (Layer 2)
│   │   │   ├── agent.py              # LangGraph agent wrapper (Layer 3)
│   │   │   └── workflow.py           # LangGraph workflow definition
│   │   ├── candidate_evaluation_server/  # CrewAI-based server
│   │   │   ├── __main__.py
│   │   │   ├── agent_executor.py
│   │   │   ├── agent.py              # CrewAI agent wrapper
│   │   │   ├── candidate_evaluation_crew.py  # CrewAI Crew
│   │   │   └── config/               # Agent & Task configs
│   │   └── interview_communication_server/  # AutoGen-based server
│   │       ├── __main__.py
│   │       ├── agent_executor.py
│   │       ├── agent.py              # AutoGen agent wrapper
│   │       └── agents/               # AutoGen agent configs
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

## 🔧 Available Commands

### Service Management

```bash
# Start individual services
uv run mcp_server
uv run job_analysis_server
uv run candidate_evaluation_server
uv run interview_communication_server

# Run orchestrator for a test case
uv run recruitment_orchestrator case_fullstack_001
```

### test.py - Automated Testing

`test.py` is the main automated testing tool for the recruitment platform.

**Features:**
- **Automated Service Management** - Starts and stops all 4 servers
- **Environment Cleanup** - Clears potentially conflicting leftover processes
- **Port Detection** - Automatically detects and cleans port conflicts
- **Test Execution** - Runs all test cases sequentially
- **Log Management** - Optionally saves all server output to files
- **Result Reporting** - Shows test pass/fail statistics

**Basic Usage:**

```bash
# Run all test cases (without logs)
python test.py

# Run all test cases with logging to logs/ directory
python test.py --log
# or shorthand
python test.py -l
```

**What test.py Does:**
1. Checks `.env` configuration
2. Cleans up leftover processes on ports
3. Starts MCP Server (port 8123)
4. Starts 3 A2A Servers (ports 10001-10003)
5. Waits for all services to be ready
6. Runs each test case sequentially
7. Generates recruitment reports in `test_results/` directory
8. Shows test summary
9. Gracefully stops all servers

**Log Output Location:** (when using `--log` flag)
```
logs/test_run_YYYYMMDD_HHMMSS/
├── mcp_server.log                      # MCP tool server logs
├── job_analysis_server.log             # Job analysis service logs
├── candidate_evaluation_server.log     # Candidate evaluation service logs
├── interview_communication_server.log  # Interview communication service logs
└── orchestrator_<test_case>.log        # Orchestrator logs per test case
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

### mcp_server.py - MCP Tool Server

The MCP (Model Context Protocol) server provides shared recruitment tools to all A2A agents.

**Starting the MCP Server:**

```bash
# Auto-detect port (starts at 8123)
uv run mcp_server

# Specify custom port
uv run mcp_server --port 8200

# Specify host
uv run mcp_server --host 0.0.0.0

# Disable .env file updates
uv run mcp_server --no-update-env
```

**Auto-Configuration:**
- Automatically detects available ports
- Updates `.env` file with `MCP_SERVER_URL`
- All A2A servers automatically connect to this URL

### Available Tools

The platform provides 8 specialized recruitment tools:

| Tool | Purpose |
|------|---------|
| `unified_web_search` | Market research and job data |
| `candidate_profile_analyzer` | Candidate profile analysis |
| `multi_dimensional_candidate_evaluator` | Multi-dimensional evaluation |
| `candidate_scoring_and_ranking_system` | Systematic ranking |
| `intelligent_job_matching_engine` | Position matching |
| `comprehensive_interview_material_generator` | Interview materials |
| `email_template_generator` | Email template generation |
| `personalized_email_communication_system` | Personalized communications |

**Tool Details:**

1. **unified_web_search** - Performs web searches for recruitment research
   - Market trend analysis
   - Job posting research
   - Industry insights

2. **candidate_profile_analyzer** - Analyzes candidate profiles
   - Skills assessment
   - Experience evaluation
   - Education verification

3. **multi_dimensional_candidate_evaluator** - Multi-dimensional scoring
   - Technical skills
   - Soft skills
   - Cultural fit
   - Experience alignment

4. **candidate_scoring_and_ranking_system** - Systematic candidate ranking
   - Weighted scoring algorithms
   - Comparative analysis
   - Top candidate identification

5. **intelligent_job_matching_engine** - Matches candidates to positions
   - Skills matching
   - Experience matching
   - Requirement alignment

6. **comprehensive_interview_material_generator** - Creates interview materials
   - Technical questions
   - Behavioral questions
   - Assessment frameworks

7. **email_template_generator** - Generates email templates
   - Interview invitations
   - Rejection letters
   - Follow-up emails

8. **personalized_email_communication_system** - Personalized communications
   - Candidate-specific customization
   - Context-aware messaging
   - Professional tone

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

- **Multi-Framework Integration** - LangGraph, CrewAI, and AutoGen working together via A2A protocol
- **Framework-Agnostic Communication** - A2A protocol enables seamless inter-framework messaging
- **Graph-Based Reasoning** - LangGraph for structured job analysis workflows
- **Multi-Agent Collaboration** - CrewAI for collaborative candidate evaluation
- **Conversational AI** - AutoGen for dynamic interview material generation
- **MCP Tool Sharing** - 8 recruitment tools accessible to all frameworks
- **Automated Service Management** - Batch execution with automatic server startup/shutdown
- **Structured Reports** - Markdown reports for each workflow stage
- **Distributed Tracing** - Optional OpenTelemetry + Langfuse integration for observability

## 📝 Development Guide

### Adding New A2A Services

1. **Choose your framework** - LangGraph, CrewAI, AutoGen, or any other
2. **Create service directory:**
   ```bash
   mkdir -p src/a2a_servers/new_service
   ```

3. **Implement three-layer architecture:**
   
   **Layer 1: Server Entry Point (`__main__.py`)**
   - Framework-agnostic A2A server setup
   - Uses A2A SDK for HTTP server
   
   **Layer 2: A2A Protocol Bridge (`agent_executor.py`)**
   - Translates A2A requests to framework calls
   - Converts framework responses to A2A format
   
   **Layer 3: Framework-Specific Agent (`agent.py`)**
   - LangGraph: Define graph workflow
   - CrewAI: Define crew and agents
   - AutoGen: Define assistant configuration

4. **Update dependencies in `pyproject.toml`:**
   ```toml
   dependencies = [
       "your-framework>=version",
   ]
   ```

5. **Update `test.py` with new service configuration**

### Framework-Specific Examples

**LangGraph Service:**
```python
# agent.py
from langgraph.graph import StateGraph

graph = StateGraph(...)
graph.add_node("analyze", analyze_node)
graph.compile()
```

**CrewAI Service:**
```python
# agent.py
from crewai import Agent, Task, Crew

crew = Crew(agents=[...], tasks=[...])
result = crew.kickoff()
```

**AutoGen Service:**
```python
# agent.py
from autogen_agentchat.agents import AssistantAgent

agent = AssistantAgent(name="...", model_client=...)
result = await agent.run(task=...)
```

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
