# SQL Assistant Crew

A multi-agent SQL assistant powered by CrewAI with MCP (Model Context Protocol) architecture.

## Project Overview

This project implements an intelligent SQL assistant using the CrewAI framework with MCP architecture. It converts natural language queries into SQL statements through multi-agent collaboration, including query generation, code review, compliance checking, and result interpretation.

## Architecture

**MCP-Based Design**: The project uses the Model Context Protocol (MCP) to expose database tools via a server-client architecture:
- **MCP Server**: Provides database operations (schema retrieval, query execution, validation) via SSE transport
- **Main Application**: Consumes MCP tools through `MCPServerAdapter`
- **Cross-Process Communication**: Database path synchronized via environment variables and `.env` file

### Tool Filtering

Each agent only has access to the tools it needs, reducing token usage and improving focus:

| Agent | Allowed Tools | Purpose |
|-------|--------------|----------|
| **SQL Generator** | `get_database_schema`, `get_table_sample`, `get_column_stats` | Schema exploration and data sampling |
| **SQL Reviewer** | `validate_sql_syntax`, `get_database_schema` | Syntax validation and schema verification |
| **Compliance Checker** | None | Policy-based compliance checking |
| **Result Interpreter** | None | Interprets provided results |

This approach enhances security, reduces token consumption, and improves agent focus.

## Core Features

- **Natural Language to SQL**: Converts user questions into SQL queries
- **Multi-Agent Collaboration**: Query generator, code reviewer, compliance checker, and result interpreter work together
- **MCP Architecture**: Scalable tool distribution via Model Context Protocol
- **Single Process**: All crews run in the same process, communicating via direct calls
- **Security and Compliance**: Validates queries for data privacy and governance compliance
- **Automated Testing**: Complete test framework with automatic MCP server management
- **Result Interpretation**: Provides business-friendly explanations of query results
- **Observability**: Integrated tracing with Langfuse for monitoring and debugging
- **Automatic Scoring**: Comprehensive quality scoring system that evaluates SQL generation, compliance, execution, and interpretation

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
LANGFUSE_HOST=http://localhost:3001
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

The `test.py` script provides automated testing with automatic MCP server management:

```bash
# Run all tests
python test.py

# Run specific test case
python test.py --test-case 001

# Run single question
python test.py --test-case 001 --question-index 5

# Limit questions per case
python test.py --max-questions 3

# Continue on errors
python test.py --continue-on-error
```

**Features**:
- **Automatic MCP Management**: Starts and stops MCP server automatically
- **Port Detection**: Auto-detects available port (starting from 8123)
- **Environment Sync**: Updates `.env` with MCP_SERVER_URL
- **Process Cleanup**: Graceful server shutdown
- **Test Summary**: Reports success rate and execution time

**How it works**:
1. Checks for existing MCP server processes
2. Starts MCP server on available port
3. Waits for server to be ready
4. Runs test cases sequentially
5. Generates summary report
6. Stops MCP server gracefully

### Manual Workflow (Advanced)

For manual control, start the MCP server and orchestrator separately:

#### Step 1: Start MCP Server

In **Terminal 1**, start the MCP server:

```bash
# Start MCP server (auto-detects free port)
uv run mcp_server

# Or specify port
uv run mcp_server --port 8123

# Or specify host
uv run mcp_server --host 0.0.0.0 --port 8123
```

The server will:
- Auto-detect an available port (starting from 8123)
- Update `.env` file with `MCP_SERVER_URL`
- Display: "Server listening on 127.0.0.1:8123"

**Keep this terminal running!**

#### Step 2: Run Orchestrator

In **Terminal 2**, run the orchestrator:

```bash
# Run specific test question
python src/orchestrator/orchestrator.py --test-case 001 --question-index 0

# Run different test case
python src/orchestrator/orchestrator.py --test-case ecommerce --question-index 2
```

#### Workflow Steps

The orchestrator coordinates three CrewAI crews:

1. **SQL Generation Crew**
   - SQL Generator agent: Creates initial query from natural language
   - SQL Reviewer agent: Validates and optimizes the query
   - Tools: `get_database_schema`, `get_table_sample`, `validate_sql_syntax`
   - Returns: Reviewed SQL query

2. **Compliance Checker Crew**
   - Compliance Officer agent: Validates against security policies
   - No tools (policy-based checking)
   - Checks for PII exposure, dangerous patterns
   - Returns: Compliance report with PASS/FAIL verdict

3. **Query Execution** (Orchestrator)
   - Executes approved SQL on database
   - Returns query results

4. **Result Interpreter Crew**
   - Business Analyst agent: Generates insights and recommendations
   - No tools (interpretation only)
   - Returns: Formatted business interpretation

#### Output

Execution results are displayed in the console and include:
- Generated and reviewed SQL queries
- Compliance check results
- Query execution results
- Business interpretation of results
- Langfuse trace ID for debugging

### Component Details

#### mcp_server.py - Database Tool Server

Provides database access tools via MCP protocol.

**Usage**:
```bash
# Auto-detect port (recommended)
uv run mcp_server

# Specify port
uv run mcp_server --port 8123

# Bind to all interfaces
uv run mcp_server --host 0.0.0.0
```

**Behavior**:
- Auto-detects available port (starts from 8123)
- Updates `MCP_SERVER_URL` in `.env` file
- Exposes tools via SSE (Server-Sent Events) transport
- Runs as independent process

**Available Tools**:
1. `run_sql_query` - Execute SQL queries
2. `get_database_schema` - Get complete schema with samples
3. `get_table_sample` - Sample rows from tables
4. `validate_sql_syntax` - Validate SQL syntax
5. `get_column_stats` - Get column statistics

**Database Path Configuration**:
- Reads from `SQL_ASSISTANT_DB_PATH` environment variable
- Updated by orchestrator before workflow execution
- Enables cross-process database access

#### orchestrator.py - Main Entry Point

Coordinates the complete workflow by managing three CrewAI crews.

**Usage**:
```bash
# Run single test question
python src/orchestrator/orchestrator.py --test-case 001 --question-index 0
```

**Responsibilities**:
- Initializes three specialized crews (SQL Generation, Compliance, Interpretation)
- Manages workflow execution across crews
- Executes SQL on database
- Saves execution results with scoring
- Integrates Langfuse tracing

**Architecture**:
- All crews run in the same process
- Crews access MCP tools via `MCPServerAdapter`
- Direct crew-to-crew communication
- Shared LLM and MCP adapter instances

## Project Structure

```
SQL_assistant-MCP/
├── src/
│   ├── crews/                          # CrewAI crew definitions
│   │   ├── sql_generation/             # SQL generation crew
│   │   │   ├── __init__.py
│   │   │   ├── crew.py                 # Crew configuration
│   │   │   ├── agents.yaml             # Agent definitions
│   │   │   └── tasks.yaml              # Task definitions
│   │   ├── compliance_checker/         # Compliance crew
│   │   │   ├── __init__.py
│   │   │   ├── crew.py
│   │   │   ├── agents.yaml
│   │   │   └── tasks.yaml
│   │   └── result_interpreter/         # Interpretation crew
│   │       ├── __init__.py
│   │       ├── crew.py
│   │       ├── agents.yaml
│   │       └── tasks.yaml
│   ├── orchestrator/
│   │   ├── __init__.py
│   │   └── orchestrator.py             # Main entry point
│   ├── shared/
│   │   ├── __init__.py
│   │   ├── factory.py                  # LLM and adapter factory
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
├── test.py                             # Automated test runner
├── scoring.py                          # Quality scoring system
├── pyproject.toml                      # Dependencies (MCP, CrewAI)
├── .env                                # Environment configuration
└── README.md                           # This file
```

## Multi-Agent System

### SQL Generation Crew

**Location**: `src/crews/sql_generation/`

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

### Compliance Checker Crew

**Location**: `src/crews/compliance_checker/`

**Agent**:
- **Compliance Officer**
  - Role: Data Privacy and Governance Officer
  - Validates queries against security policies
  - Checks for PII exposure and policy compliance
  - No tools (policy-based checking)

**Output**: `compliance_report` (with verdict)

### Result Interpreter Crew

**Location**: `src/crews/result_interpreter/`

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
- `LANGFUSE_HOST`: Langfuse server URL (default: http://localhost:3001)

### Model Configuration

Default model: `gpt-4o-mini`

To modify the model, update `config/agents.yaml` in the agent definitions.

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
- Check: `python src/SQL_assistant/tools/mcp_server.py` for errors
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
uv run python -m SQL_assistant.main --list-cases

# Verify test case structure
ls test_cases/<case_name>/
```

**Module Import Errors**
```bash
# Ensure running from project root
cd /path/to/SQL_assistant-MCP

# Install package
uv pip install -e .

# Run as module
uv run python -m SQL_assistant.main --list-cases
```

## Extending the Project

### Adding Test Cases

1. Create directory: `test_cases/<new_case_name>/`
2. Add `database.sqlite` with your database
3. Create `questions.json` with test questions
4. Optional: Add `create_db.py` to regenerate database

### Customizing Agents

Agent behavior is defined in `src/SQL_assistant/config/`:
- `agents.yaml`: Agent roles, goals, and backstories
- `tasks.yaml`: Task descriptions and expected outputs

Modify these files to adjust agent behavior without changing code.

### Supporting Additional Databases

To support databases beyond SQLite:
1. Extend `src/SQL_assistant/tools/mcp_server.py`
2. Add connection handling for new database type in tool functions
3. Update schema retrieval logic
4. Test with new database instances

### Understanding MCP Architecture

For detailed information:
- **[MCP_MIGRATION.md](./MCP_MIGRATION.md)**: Complete MCP architecture guide
- **[DATABASE_PATH_FIX.md](./DATABASE_PATH_FIX.md)**: Cross-process database path solution
- **[TEST_RUNNER.md](./TEST_RUNNER.md)**: Automated testing with MCP management
- **[QUICKSTART_MCP.md](./QUICKSTART_MCP.md)**: Quick MCP setup guide