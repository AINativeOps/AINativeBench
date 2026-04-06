# SQLAssistant-H_A2A

A distributed multi-agent SQL assistant using A2A (Agent-to-Agent) protocol with multi-framework integration.

## Project Overview

This project implements a distributed SQL assistant that converts natural language queries into SQL statements through multi-agent collaboration. It uses **A2A protocol** for agent communication and integrates **three different agent frameworks** for different tasks:

- **SQL Generation**: CrewAI-based crew for query generation and review
- **Compliance Checking**: LangGraph-based workflow for security validation
- **Result Interpretation**: AutoGen-based agent for business analysis

## Architecture

**A2A Mixed Architecture**: The project uses Agent-to-Agent protocol for distributed agent communication:

```
User Query
    ↓
Orchestrator (coordinates workflow)
    ↓
    ├─→ SQL Generation Server (11001)      [CrewAI]
    ├─→ Compliance Checker Server (11002)  [LangGraph]
    └─→ Result Interpreter Server (11003)  [AutoGen]
         ↑
         └─ MCP Server (8123) - Database tools
```

**Key Components**:
- **A2A Servers**: Independent HTTP servers communicating via JSONRPC 2.0
- **MCP Server**: Provides database operations (schema retrieval, query execution, validation)
- **Orchestrator**: Coordinates the complete workflow by calling A2A servers
- **Multi-Framework**: Leverages strengths of CrewAI, LangGraph, and AutoGen

### A2A Server Architecture

Each server runs independently and communicates via HTTP:

| Server | Framework | Port | Purpose |
|--------|-----------|------|----------|
| **SQL Generation** | CrewAI | 11001 | Generates and reviews SQL queries |
| **Compliance Checker** | LangGraph | 11002 | Validates security and compliance |
| **Result Interpreter** | AutoGen | 11003 | Interprets results with business insights |
| **MCP Server** | Native | 8123 | Provides database access tools |

**Benefits**:
- **Framework Flexibility**: Use the best framework for each task
- **Independent Scaling**: Scale servers independently based on load
- **Fault Isolation**: Server failures don't crash the entire system
- **Easy Debugging**: Each server can be tested independently

## Core Features

- **A2A Protocol**: Distributed agent communication via JSONRPC 2.0 over HTTP
- **Multi-Framework Integration**: Combines CrewAI, LangGraph, and AutoGen in a single workflow
- **Natural Language to SQL**: Converts user questions into SQL queries
- **Security and Compliance**: LangGraph-based compliance validation with retry logic
- **Business Intelligence**: AutoGen-powered result interpretation
- **Automated Testing**: Complete test framework with automatic server management
- **Observability**: Integrated tracing with Langfuse and OpenTelemetry
- **Automatic Scoring**: Comprehensive quality scoring system that evaluates all workflow stages

## Requirements

- Python >= 3.10, < 3.14
- OpenAI API key

## Quick Start

### 1. Install Dependencies

Use uv to install dependencies:

```bash
# Install uv (if not already installed)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Sync project dependencies
uv sync
```

### 2. Environment Configuration

Create a `.env` file with your OpenAI API key:

```bash
OPENAI_API_KEY=your_openai_api_key_here
```

Optional Langfuse configuration for tracing:

```bash
LANGFUSE_SECRET_KEY=your_secret_key
LANGFUSE_PUBLIC_KEY=your_public_key
LANGFUSE_BASE_URL=http://localhost:3000
```

Optional per-agent model configuration:

```bash
SQL_GENERATOR_MODEL=gpt-4o-mini
SQL_REVIEWER_MODEL=gpt-4o-mini
COMPLIANCE_CHECKER_MODEL=gpt-4o-mini
RESULT_INTERPRETER_MODEL=gpt-4o-mini
```

MCP Server configuration (auto-managed):

```bash
# Auto-updated by mcp_server on startup
MCP_SERVER_URL=http://127.0.0.1:8123/sse

# Auto-updated by main.py during execution
SQL_ASSISTANT_DB_PATH=/absolute/path/to/database.sqlite
```

### 3. Test Cases

The project includes test cases in the `test_cases/` directory. Each test case contains:
- `database.sqlite`: SQLite database file
- `questions.json`: Test questions with metadata
- `create_db.py`: Script to regenerate the database

## Usage

### Quick Start with test.py (Recommended)

The `test.py` script provides automated testing with automatic server management. It handles all A2A servers and the MCP server:

```bash
# Run all tests (automatically starts/stops MCP server)
python test.py

# Run specific test case
python test.py --test-case ecommerce

# Run single question
python test.py --test-case ecommerce --question-index 5

# Limit questions per case
python test.py --max-questions 3

# Continue on errors
python test.py --continue-on-error
```

**Features**:
- **Automatic Server Management**: Starts all 4 servers (MCP + 3 A2A servers)
- **Port Detection**: Auto-detects available ports from `.env`
- **Process Cleanup**: Cleans up any leftover processes before starting
- **Graceful Shutdown**: Terminates servers cleanly after tests
- **Logging**: Optional logging to `logs/` directory with `--log` flag
- **Test Summary**: Reports success rate and execution time

**How it works**:
1. Validates environment configuration
2. Cleans up any existing server processes
3. Starts all servers (MCP Server + 3 A2A Servers)
4. Verifies all servers are running
5. Runs test cases sequentially
6. Generates summary report
7. Stops all servers gracefully

### Manual Workflow (Advanced)

For manual server control, start each server in a separate terminal:

#### Step 1: Start MCP Server

In **Terminal 1**:

```bash
# Start MCP server (provides database tools)
uv run mcp_server

# Or specify port
uv run mcp_server --port 8123
```

The server will update `.env` with `MCP_SERVER_URL`.

#### Step 2: Start A2A Servers

In **Terminal 2-4**, start each A2A server:

```bash
# Terminal 2: SQL Generation Server (CrewAI)
uv run a2a_sql_generation

# Terminal 3: Compliance Checker Server (LangGraph)
uv run a2a_compliance_checker

# Terminal 4: Result Interpreter Server (AutoGen)
uv run a2a_result_interpreter
```

Each server will:
- Listen on its configured port (11001, 11002, 11003)
- Display "A2A server listening on..."
- Wait for JSONRPC requests

**Keep all terminals running!**

#### Step 3: Run Orchestrator

In **Terminal 5**, run the orchestrator:

```bash
# Run specific test question
python src/orchestrator/orchestrator.py --test-case 001 --question-index 0

# Run all questions in one test case
python src/orchestrator/orchestrator.py --test-case 001 --all-questions

# Resolve test case by sorted directory index
python src/orchestrator/orchestrator.py --test-case-index 0 --all-questions
```

#### Workflow Steps

The orchestrator coordinates the following workflow:

1. **SQL Generation** (CrewAI Server)
   - Receives natural language query
   - SQL Generator agent creates initial query
   - SQL Reviewer agent validates and optimizes
   - Returns reviewed SQL query

2. **Compliance Check** (LangGraph Server)
   - Receives SQL query
   - Validates against security policies
   - Checks for PII exposure, dangerous patterns
   - Returns compliance report with PASS/FAIL verdict
   - **Retry Logic**: If failed, orchestrator retries with context (max 3 attempts)

3. **Query Execution** (Orchestrator)
   - Executes approved SQL on local database
   - Returns query results

4. **Result Interpretation** (AutoGen Server)
   - Receives query results
   - Generates business insights and recommendations
   - Returns formatted interpretation

#### Output

Execution results are displayed in the console and include:
- Generated and reviewed SQL queries
- Compliance check results
- Query execution results
- Business interpretation of results
- Langfuse trace ID for debugging

### Component Details

#### mcp_server.py - Database Tool Server

Provides database access tools to A2A servers via MCP protocol.

**Usage**:
```bash
# Auto-detect port (recommended)
uv run mcp_server

# Specify port
uv run mcp_server --port 8123
```

**Behavior**:
- Auto-detects available port (starts from 8123)
- Updates `MCP_SERVER_URL` in `.env` file
- Exposes database tools via SSE transport

**Available Tools**:
1. `run_sql_query` - Execute SQL queries
2. `get_database_schema` - Get complete schema
3. `get_table_sample` - Sample rows from tables
4. `validate_sql_syntax` - Validate SQL syntax
5. `get_column_stats` - Get column statistics

**Database Path Configuration**:
- Reads from `SQL_ASSISTANT_DB_PATH` environment variable
- Updated by orchestrator before workflow execution
- Enables cross-process database access

#### orchestrator.py - Workflow Coordinator

Coordinates the complete workflow by calling A2A servers.

**Usage**:
```bash
# Run single test question
python src/orchestrator/orchestrator.py --test-case 001 --question-index 0

# Run all questions in a case
python src/orchestrator/orchestrator.py --test-case 001 --all-questions

# Run one case selected by index
python src/orchestrator/orchestrator.py --test-case-index 0 --all-questions
```

**Responsibilities**:
- Calls SQL Generation Server for query creation
- Calls Compliance Checker Server for validation
- Executes SQL on local database
- Calls Result Interpreter Server for analysis
- Implements retry logic for compliance failures
- Saves execution results with scoring

**Environment Variables**:
```bash
SQL_GENERATION_A2A_URL=http://localhost:11001
COMPLIANCE_CHECKER_A2A_URL=http://localhost:11002
RESULT_INTERPRETER_A2A_URL=http://localhost:11003
MCP_SERVER_URL=http://127.0.0.1:8123/sse
MAX_CREW_RETRIES=2  # Orchestrator-level retries
```

**Retry Mechanisms**:
1. **Orchestrator-level retries**: For server errors/exceptions (max 2)
2. **Business-level retries**: For compliance failures (max 2)
3. Context propagation: Failed attempts inform retry attempts

**Recommended Kubernetes execution**

Use [job-orchestrator-single-case-mysql-ephemeral.yaml](/home/AINativeBench/SQLAssistant-H_A2A-k8s/k8s/job-orchestrator-single-case-mysql-ephemeral.yaml)
for benchmark execution in Kubernetes.

**Single Test Case with Ephemeral MySQL Tables**:
Use [job-orchestrator-single-case-mysql-ephemeral.yaml](/home/AINativeBench/SQLAssistant-H_A2A-k8s/k8s/job-orchestrator-single-case-mysql-ephemeral.yaml)
when you want to keep the shared MySQL deployment but only load one case at a time.

This job will:
- drop all current tables from the target MySQL database,
- import one case from `test_cases/<id>/database.sqlite` with original table names,
- run the orchestrator,
- and drop the imported tables on exit.

Use one environment variable to control the target:
- `CASE_SPEC=001`: run all questions in case `001`
- `CASE_SPEC=001:0`: run only question `0` in case `001`

Example:
```bash
kubectl delete job -n sql-assistant orchestrator-single-case-mysql-ephemeral-job --ignore-not-found
kubectl create -f k8s/job-orchestrator-single-case-mysql-ephemeral.yaml
kubectl logs -n sql-assistant job/orchestrator-single-case-mysql-ephemeral-job -f
```

This mode is intended for serial execution only. Do not run multiple ephemeral MySQL jobs in parallel.

The bundled MySQL Deployment is intentionally ephemeral. It uses `emptyDir`, so data is not persisted across Pod recreation.

**Run multiple cases serially**

Use the helper script:

```bash
bash scripts/run_cases.sh 001 002 003
```

Or mix whole cases and single questions:

```bash
bash scripts/run_cases.sh 001 002:0 003:1
```

Useful options:

```bash
# Preview rendered YAML without submitting Jobs
bash scripts/run_cases.sh --dry-run 001 002:0

# Submit Jobs but do not print logs afterwards
bash scripts/run_cases.sh --no-logs 001 002
```

**Important note about MySQL vs test_cases/**:
In Kubernetes the current ConfigMap sets `DB_TYPE=mysql`. That means the services read data
from MySQL, not from `test_cases/<id>/database.sqlite`. The `create_db.py` files are not
automatically executed in the cluster.

So if you want each test case to use its own dataset in Kubernetes, you need one of these:

1. Import each case's schema/data into MySQL before running that Job.
2. Switch the workload to `DB_TYPE=sqlite` and mount/use the per-case SQLite file.

If you do neither, multiple test cases will all query the same MySQL database contents.

#### A2A Servers

Each A2A server wraps a specific agent framework:

**1. SQL Generation Server** (`a2a_sql_generation`)
- Framework: CrewAI
- Port: 11001
- Agents: SQL Generator + SQL Reviewer
- Tools: `get_database_schema`, `get_table_sample`, `validate_sql_syntax`

**2. Compliance Checker Server** (`a2a_compliance_checker`)
- Framework: LangGraph
- Port: 11002
- Workflow: State-based compliance validation
- No tools (policy-based checking)

**3. Result Interpreter Server** (`a2a_result_interpreter`)
- Framework: AutoGen
- Port: 11003
- Agents: Business Analyst
- No tools (interpretation only)


## Project Structure

```
SQLAssistant-H_A2A/
├── src/
│   ├── a2a_servers/                    # A2A server implementations
│   │   ├── sql_generation/             # CrewAI-based SQL generation
│   │   │   ├── __main__.py             # A2A server entry point
│   │   │   ├── agent_executor.py       # Crew execution logic
│   │   │   └── sql_generation_crew.py  # CrewAI crew definition
│   │   ├── compliance_checker/         # LangGraph-based compliance
│   │   │   ├── __main__.py             # A2A server entry point
│   │   │   ├── agent_executor.py       # Graph execution logic
│   │   │   └── compliance_checker_langgraph.py  # LangGraph workflow
│   │   └── result_interpreter/         # AutoGen-based interpretation
│   │       ├── __main__.py             # A2A server entry point
│   │       ├── agent_executor.py       # Agent execution logic
│   │       └── result_interpreter_autogen.py  # AutoGen agent
│   ├── orchestrator/
│   │   ├── orchestrator.py             # Main workflow coordinator
│   │   └── README.md                   # Orchestrator documentation
│   ├── shared/
│   │   ├── langfuse_compat.py          # Langfuse v4 tracing helpers
│   │   └── models.py                   # Pydantic models
│   └── tools/
│       ├── mcp_server.py               # MCP database tool server
│       ├── db_helper.py                # Database operations
│       └── cost_helper.py              # Cost tracking
├── test_cases/                         # Test databases and questions
│   ├── 001/, 002/, 003/, ...           # Numbered test cases
│   │   ├── database.sqlite             # SQLite database
│   │   ├── questions.json              # Test questions
│   │   └── create_db.py                # Database generator
├── test_results/                       # Test execution results
├── logs/                               # Server logs (when using --log)
├── test.py                             # Automated test runner
├── scoring.py                          # Quality scoring system
├── pyproject.toml                      # Dependencies (A2A, MCP, multi-framework)
├── .env                                # Environment configuration
└── README.md                           # This file
```

## Multi-Agent System

### SQL Generation Server (CrewAI)

**Framework**: CrewAI  
**Port**: 11001

**Agents**:
1. **SQL Generator**
   - Role: Senior Data Analyst
   - Converts natural language into SQL queries
   - Tools: `get_database_schema`, `get_table_sample`, `get_column_stats`

2. **SQL Reviewer**
   - Role: SQL Code Reviewer
   - Reviews and optimizes SQL for correctness
   - Tools: `validate_sql_syntax`, `get_database_schema`

**Output**: `reviewed_sqlquery`

### Compliance Checker Server (LangGraph)

**Framework**: LangGraph  
**Port**: 11002

**Workflow States**:
1. **Analyze Query**: Parse SQL structure
2. **Check Policies**: Validate against security rules
3. **Generate Report**: Create compliance report
4. **Determine Verdict**: Return PASS or FAIL

**Features**:
- State-based workflow execution
- Conditional branching logic
- No external tools (policy-based)

**Output**: `compliance_report` (with verdict)

### Result Interpreter Server (AutoGen)

**Framework**: AutoGen  
**Port**: 11003

**Agent**:
- **Business Analyst**
  - Role: Business Intelligence Analyst
  - Translates query results into insights
  - Provides actionable recommendations
  - No tools (interpretation only)

**Output**: `title`, `summary`, `insights`, `recommendations`

## Configuration

### Environment Variables

Required:
- `OPENAI_API_KEY`: OpenAI API key for LLM operations

Optional (for tracing):
- `LANGFUSE_SECRET_KEY`: Langfuse secret key
- `LANGFUSE_PUBLIC_KEY`: Langfuse public key
- `LANGFUSE_BASE_URL`: Langfuse server URL (default: http://localhost:3000)

### Model Configuration

Default model: `gpt-4o-mini`

Models are configured per agent via environment variables:
- `SQL_GENERATOR_MODEL`
- `SQL_REVIEWER_MODEL`
- `COMPLIANCE_CHECKER_MODEL`
- `RESULT_INTERPRETER_MODEL`

In Kubernetes, these are defined in [configmap.yaml](/home/AINativeBench/SQLAssistant-H_A2A-k8s/k8s/configmap.yaml).

### Tracing Metadata

The project uses Langfuse v4 as the primary tracing backend with OpenTelemetry/OpenLit instrumentation.

In Kubernetes, each workload now exports explicit resource metadata so traces are easier to debug:
- `OTEL_SERVICE_NAME`: human-readable service name such as `sql-generation` or `result-interpreter`
- `POD_NAME`: current pod name
- `POD_IP`: current pod IP
- `NODE_NAME`: Kubernetes node name
- `OTEL_RESOURCE_ATTRIBUTES`: resource attributes forwarded into traces

This removes most `service.name=unknown_service` cases and makes it easier to locate the exact pod/node that produced a span.

### Test Case Format

Questions in `questions.json` follow this structure:

```json
{
  "test_case_name": "Sample Test Case",
  "description": "Description of the test case",
  "questions": [
    {
      "id": 0,
      "question": "What is the total revenue?",
      "category": "Aggregation",
      "difficulty": "Easy"
    }
  ]
}
```

## Scoring System

The SQL Assistant includes an automatic quality scoring system that evaluates each execution across four dimensions:

### Scoring Dimensions

1. **SQL Quality (30 points)**
   - Valid SQL generated (15 points)
   - Proper SQL structure (10 points)
   - No dangerous patterns (5 points)

2. **Compliance Check (30 points)**
   - Compliance check performed (10 points)
   - Query passed compliance (20 points)

3. **Execution Success (20 points)**
   - Query executed successfully (20 points)

4. **Result Interpretation (20 points)**
   - Interpretation provided (10 points)
   - Meaningful analysis (10 points)

The scoring system is designed to be:
- **Strict**: Zero tolerance for critical failures
  - SQL comments (e.g., `-- Cannot answer`) = 0 points
  - Execution failures = 0 points
  - Compliance FAIL = 0 points
  - "Query not executed due to compliance" = 0 points
- **Cross-Dimension Penalty**: Applies additional penalties for inconsistent results
  - If SQL quality ≥ 25/30 but execution fails → 30% SQL penalty
  - Example: SQL syntax perfect (30→21) but query failed due to non-existent table
  - This ensures scores reflect actual usability, not just syntax correctness
- **Accurate**: Proper PASS/FAIL verdict detection from compliance reports
- **Universal**: Works across different database types and query complexities
- **Clear**: Unambiguous scoring criteria for objective evaluation

### Grading Scale

- **A+ (95-100)**: Excellent performance
- **A (90-94)**: Outstanding
- **B+ (85-89)**: Very good
- **B (80-84)**: Good
- **C+ (75-79)**: Above average
- **C (70-74)**: Average
- **D (60-69)**: Below average
- **F (0-59)**: Needs improvement

### Score Output

Each execution log (`execution_log.json`) includes a `score` field with:
- `total_score`: Overall score (0-100)
- `grade`: Letter grade (A+ to F)
- `breakdown`: Detailed scores for each dimension
- `summary`: Text summary of the evaluation

Example - Successful Query:
```json
{
  "score": {
    "total_score": 90,
    "grade": "A",
    "breakdown": {
      "sql_quality": {"score": 30, "details": ["✓ Valid SQL query generated (15/15)", "✓ Proper SELECT structure (10/10)", "✓ No dangerous patterns (5/5)"]},
      "compliance": {"score": 30, "details": ["✓ Compliance check performed (10/10)", "✓ Query passed compliance - VERDICT: PASS (20/20)"]},
      "execution": {"score": 20, "details": ["✓ Query executed successfully (20/20)"]},
      "interpretation": {"score": 10, "details": ["✓ Interpretation provided (10/10)", "✗ Lacks analytical depth (0/10)"]}
    }
  }
}
```

Example - Failed Query (No SQL):
```json
{
  "score": {
    "total_score": 10,
    "grade": "F",
    "breakdown": {
      "sql_quality": {"score": 0, "details": ["✗ No SQL query generated (0/15)"]},
      "compliance": {"score": 10, "details": ["✓ Compliance check performed (10/10)", "✗ Query failed compliance - VERDICT: FAIL (0/20)"]},
      "execution": {"score": 0, "details": ["✗ Query blocked by compliance check (0/20)"]},
      "interpretation": {"score": 0, "details": ["✗ No valid interpretation - query not executed (0/20)"]}
    }
  }
}
```

Example - Failed Query (SQL Syntax OK but Execution Failed):
```json
{
  "score": {
    "total_score": 41,
    "grade": "F",
    "breakdown": {
      "sql_quality": {
        "score": 21,
        "details": [
          "✓ Valid SQL query generated (15/15)",
          "✓ Proper SELECT structure (10/10)",
          "✓ No dangerous patterns (5/5)",
          "⚠ Penalty applied: SQL passed syntax check but execution failed (30→21)"
        ]
      },
      "compliance": {"score": 10, "details": ["✓ Compliance check performed (10/10)", "✗ Query failed compliance - VERDICT: FAIL (0/20)"]},
      "execution": {"score": 0, "details": ["✗ Query execution failed with errors (0/20)"]},
      "interpretation": {"score": 10, "details": ["✓ Interpretation provided (10/10)", "✗ Lacks analytical depth (0/10)"]}
    }
  }
}
```

## Development

### Using uv

This project uses `uv` for dependency management:

- **Fast**: Dependency resolution faster than pip
- **Reproducible**: Lock file ensures consistent environments
- **Simple**: Automatic virtual environment management

### Adding Dependencies

```bash
# Add a new dependency
uv add package_name

# Update dependencies
uv sync
```

### Security Considerations

- Never run queries on production databases without review
- Use read-only database connections when possible
- Configure minimum privilege database users
- Monitor generated SQL queries for suspicious patterns

## Troubleshooting

### MCP Server Issues

**"Timeout waiting for host:port"**
- MCP server failed to start within 30 seconds
- Check: `python src/SQLAssistant/tools/mcp_server.py` for errors
- Check port availability: `lsof -i :8123`

**"Database path not set" Error**
- MCP server cannot access database path
- **Solution**: Ensure `main.py` sets database path before workflow
- **Check**: `.env` file contains `SQL_ASSISTANT_DB_PATH`
- **Manual fix**: `echo "SQL_ASSISTANT_DB_PATH=/path/to/db.sqlite" >> .env`

**MCP Server Port Already in Use**
- Server auto-detects next available port (8124, 8125...)
- No manual intervention needed
- Check `.env` for actual port: `cat .env | grep MCP_SERVER_URL`

**MCP Server Not Stopping**
- `test.py` handles this automatically with terminate → kill
- Manual cleanup: `pkill -f mcp_server.py` or `lsof -ti :8123 | xargs kill -9`

### Common Issues

**Dependency Installation Failure**
```bash
# Clear cache and reinstall
uv cache clean
uv sync --reinstall

# Install with MCP dependencies
uv pip install -e .
```

**OpenAI API Errors**
- Verify API key in `.env` file
- Check API quota and rate limits
- Ensure network connectivity to OpenAI services

**Test Case Not Found**
```bash
# List available test cases
uv run python -m SQLAssistant.main --list-cases

# Verify test case structure
ls test_cases/<case_name>/
```

**Module Import Errors**
```bash
# Ensure running from project root
cd /path/to/SQLAssistant-MCP

# Install package
uv pip install -e .

# Run as module
uv run python -m SQLAssistant.main --list-cases
```

## Extending the Project

### Adding Test Cases

1. Create directory: `test_cases/<new_case_name>/`
2. Add `database.sqlite` with your database
3. Create `questions.json` with test questions
4. Optional: Add `create_db.py` to regenerate database

### Customizing Agents

Agent behavior is defined in `src/SQLAssistant/config/`:
- `agents.yaml`: Agent roles, goals, and backstories
- `tasks.yaml`: Task descriptions and expected outputs

Modify these files to adjust agent behavior without changing code.

### Supporting Additional Databases

To support databases beyond SQLite:
1. Extend `src/SQLAssistant/tools/mcp_server.py`
2. Add connection handling for new database type in tool functions
3. Update schema retrieval logic
4. Test with new database instances

### Understanding A2A Architecture

Key concepts:
- **A2A Protocol**: JSONRPC 2.0 for agent communication
- **Multi-Framework**: Integrates CrewAI, LangGraph, AutoGen
- **MCP Tools**: Database access via Model Context Protocol
- **Distributed**: Each server runs independently
- **Tracing**: OpenTelemetry context propagation across servers
