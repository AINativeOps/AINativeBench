# Game Builder Crew

An AI-powered game development tool that automatically generates Python game code from natural language descriptions using CrewAI framework.

## Features

- 🎮 **AI Game Generation**: Transform game descriptions into playable Python games
- 🔧 **Multiple Interfaces**: Command-line, Web API, and Streamlit web interface
- 🛠 **Code Validation**: Automatic syntax checking and AI-powered error fixing
- 📁 **Result Management**: Organized execution results with metadata tracking
- 🧪 **Test Cases**: 5 pre-built game examples (Snake, Pac-Man, Tetris, Space Invaders)
- 🔍 **Langfuse Tracing**: Optional full observability of AI agent execution
- 🤖 **Custom Tools**: Code validation tools integrated with AI agents

## Project Structure

```
game_builder/
├── src/game_builder_crew/
│   ├── main.py              # Main entry point - CLI interface
│   ├── crew.py              # CrewAI agents and tasks configuration
│   ├── api_server.py        # Flask REST API server
│   ├── app.py               # Streamlit web interface
│   ├── config/
│   │   ├── agents.yaml      # AI agent definitions
│   │   └── tasks.yaml       # Task workflow definitions
│   └── tools/
│       ├── code_validator_tool.py  # Python code validation tool
│       └── __init__.py      # Tool exports
├── test_cases/              # Pre-built game description JSON files
│   ├── snake.json           # Snake game template
│   ├── pacman_classic.json  # Full-featured Pac-Man
│   ├── pacman_simple.json   # Simplified Pac-Man
│   ├── tetris.json          # Tetris game
│   ├── space_invaders.json  # Space Invaders
│   └── README.md            # Test cases documentation
├── test_results/            # Generated games and execution logs
│   └── execution_YYYYMMDD_HHMMSS/  # Timestamped results
│       ├── generated_game.py       # Generated game code
│       ├── game_description.txt    # Input description
│       ├── validation_result.json  # Code validation results
│       ├── execution_metadata.json # Execution metadata + trace_id
│       ├── langfuse_trace.json     # Langfuse trace (if enabled)
│       └── README.md               # Result documentation
├── test.py                  # Batch testing script for all test cases
├── pyproject.toml           # Project dependencies
├── .env                     # Environment variables (create from .env.example)
└── .env.example             # Environment variable template
```

## Core Components

### 1. main.py - Command Line Interface (Main Entry Point)

**Purpose**: Primary entry point for game generation with comprehensive features.

**Location**: `src/game_builder_crew/main.py`

**⚠️ Prerequisite**: MCP server must be running (either manually or via `test.py`)

**Key Functions**:
- `run(json_filename)` - Main game generation orchestration
  - Creates timestamped execution directory
  - Loads game description from JSON file
  - Initializes GameBuilderCrew with MCP adapter
  - Manages Langfuse tracing lifecycle (optional)
  - Handles CrewAI execution with context managers
  - Extracts and validates generated code
  - Triggers AI-powered fixing if validation fails
  - Saves all results and metadata
  - Cleans up MCP adapter connections

- `validate_generated_code(code, timeout)` - Python code validation
  - Creates temporary file for code
  - Validates compilation with `py_compile`
  - Validates AST parsing
  - Returns (success: bool, message: str)

- `fix_code_with_ai(original_code, error_message, game_description, max_retries)` - AI error fixing
  - Iterative fixing with up to 5 retries
  - Constructs fix prompt with error context
  - Re-runs CrewAI crew for code correction
  - Validates fixed code in each iteration
  - Returns (fixed_code: str, success: bool)

- `extract_pure_code(crew_output)` - Code extraction from CrewOutput
  - Handles multiple output formats (raw, result, output)
  - Extracts code from markdown blocks (```python, ```)
  - Falls back to import statement detection
  - Returns clean Python code string

- `load_game_from_json(filename)` - Game description loader
  - Reads from `test_cases/<filename>`
  - Parses JSON and extracts "description" field
  - Returns game description string

- `list_available_test_cases()` - Test case discovery
  - Scans `test_cases/*.json`
  - Returns list of available test file names

- `retrieve_and_save_trace(trace_id, execution_dir)` - Langfuse trace retrieval
  - Attempts up to 5 retries with 2-second delays
  - Handles trace propagation delays
  - Saves trace to `langfuse_trace.json`
  - Creates error file if retrieval fails

- `create_execution_directory()` - Result directory creation
  - Creates `test_results/execution_YYYYMMDD_HHMMSS/`
  - Returns Path object for result storage

- `save_execution_results(...)` - Comprehensive result saving
  - Saves game_description.txt
  - Saves generated_game.py
  - Saves validation_result.json
  - Saves execution_metadata.json (with trace_id, timing)
  - Creates README.md with instructions

**Features**:
- ✅ JSON-based game description input (required)
- ✅ MCP server connection via MCPServerAdapter
- ✅ Automatic code validation with syntax checking
- ✅ AI-powered error detection and fixing (up to 5 retries)
- ✅ Langfuse tracing integration (optional, auto-detects availability)
- ✅ Detailed execution metadata with timing (execution_time_seconds)
- ✅ Organized result saving to timestamped directories
- ✅ Graceful error handling with ConnectionError detection
- ✅ Automatic MCP adapter cleanup (via finally block)

**Command-Line Arguments**:
- `--json <filename>` or `-j <filename>` - Specify JSON test case file in `test_cases/` (required)
- `--list` or `-l` - List all available test case files

**Execution Flow**:
1. Parse arguments (--json or --list)
2. Load environment variables (.env)
3. Initialize Langfuse (if available)
4. Create execution directory with timestamp
5. Load game description from JSON
6. Initialize GameBuilderCrew (connects to MCP server)
7. **[with mcp_adapter]** Context manager for MCP lifecycle
8. **[with langfuse span]** Optional tracing context
9. Execute crew.kickoff() for game generation
10. Extract pure code from CrewOutput
11. Validate generated code
12. If validation fails, attempt AI-powered fixing
13. Calculate execution time
14. Flush Langfuse data
15. Retrieve and save trace (with retries)
16. Save all results to execution directory
17. **[finally]** Clean up crew MCP adapter
18. Handle ConnectionError if MCP server unavailable
19. Return final code or None

### 2. test.py - Automated Testing with MCP Server Management

**Purpose**: Automated testing tool that manages MCP server lifecycle and runs all test cases sequentially.

**Key Features**:
- ✅ **Auto MCP Server Management**: Automatically starts and stops MCP server
- ✅ **Port Detection**: Reads actual port from `.env` file after server startup
- ✅ **Port Readiness Check**: Waits for TCP port to be ready before running tests
- ✅ **Graceful Shutdown**: Two-phase shutdown (terminate → kill) ensures clean exit
- ✅ **Environment Sync**: Updates `MCP_SERVER_URL` environment variable for consistency

**How it works**:
1. Starts MCP server process (auto-detects free port from 8123)
2. Waits 2 seconds for server startup and `.env` file update
3. Reads actual port from `.env` file's `MCP_SERVER_URL`
4. Validates port is ready using TCP connection test (30s timeout)
5. Updates environment variables for test execution
6. Scans `test_cases/` directory for all `.json` files
7. Executes `main.py --json <file>` for each test case
8. Displays real-time output for each test
9. Reports PASS/FAIL status with exit codes
10. **[finally]** Gracefully shuts down MCP server

**Core Functions**:
- `wait_for_port(host, port, timeout)` - TCP port readiness check with retry logic
- `run_tests()` - Main test orchestration with MCP lifecycle management

**Usage**: Perfect for CI/CD pipelines, regression testing, and validating system changes across all game types without manual server management.

### 3. crew.py - AI Agent Framework

**Purpose**: Defines the CrewAI agents and their collaboration workflow.

**Agents Defined**:
- **Senior Engineer Agent**: Generates game code from descriptions
- **QA Engineer Agent**: Reviews code for errors and quality (has code validation tool)
- **Chief QA Engineer**: Final quality assurance (has code validation tool)

**Configuration**: 
- Reads from `config/agents.yaml` and `config/tasks.yaml`
- Configures LLM (OpenAI GPT-4o by default)
- Integrates custom tools for code validation

### 4. tools/ - Custom Tool System

**Purpose**: Provides reusable tools that AI agents can invoke during execution.

**Available Tools**:
- `validate_python_code(code: str) -> str` - Validates Python code syntax, compilation, and structure

**Tool Features**:
- Syntax validation using `py_compile`
- AST parsing for code structure verification
- Timeout protection (10 seconds)
- Automatic temp file cleanup
- Caching for performance optimization

**Integration**: Tools are assigned to QA agents in `crew.py` for autonomous code validation during task execution.

### 5. api_server.py - REST API Server

**Purpose**: Flask-based HTTP API for remote game generation.

**Endpoint**: `POST /run_game_crew`

**Request Format**:
```json
{
  "game": "Game description here..."
}
```

**Features**:
- RESTful API design
- JSON request/response
- Error handling and logging
- Suitable for integration with other services

### 6. app.py - Streamlit Web Interface

**Purpose**: User-friendly web UI for game generation.

**Features**:
- Text area for game description input
- Generate button to trigger game creation
- Real-time code display
- Integration with Flask API backend
- Responsive web design

## Installation

### Prerequisites
- Python 3.10 or 3.11

### Setup
1. Clone the repository
2. Install dependencies:
   ```bash
   pip install -e .
   # or with uv (recommended)
   uv sync
   ```
3. Configure environment variables:
   ```bash
   # Create .env file
   OPENAI_API_KEY=your_openai_api_key
   OPENAI_API_BASE=your_api_base_url  # Optional
   MODEL_NAME=gpt-4o                   # Optional
   MCP_SERVER_URL=http://127.0.0.1:8123/sse  # Optional, default shown
   ```

## MCP Architecture (Model Context Protocol)

This project uses **MCP SSE (Server-Sent Events) architecture** for tool management. Tools are exposed through an independent MCP server instead of being hardcoded into the application.

### Why MCP?

- **Separation of Concerns**: Tools run as independent services
- **Reusability**: Tools can be shared across multiple projects
- **Scalability**: Tool servers can be distributed and load-balanced
- **Hot Reload**: Update tools without restarting main application
- **Language Agnostic**: Tools can be implemented in any language

### Two Usage Modes

#### Mode 1: Automatic MCP Management (Recommended - via test.py)

**Best for**: Batch testing, CI/CD, automated workflows

The `test.py` script automatically manages the MCP server lifecycle:
- ✅ Auto-starts MCP server
- ✅ Auto-detects and waits for available port
- ✅ Runs all test cases sequentially
- ✅ Auto-stops server on completion or interruption

```bash
# Single command - everything is automated
python test.py
# or with uv
uv run test.py
```

**What happens internally**:
1. Starts MCP server (auto-detects free port from 8123)
2. Waits for server to update `.env` with actual port
3. Verifies port is ready via TCP connection
4. Updates environment variables
5. Runs all test cases in `test_cases/*.json`
6. Gracefully shuts down MCP server (terminate → kill)

#### Mode 2: Manual MCP Management (for Development)

**Best for**: Development, debugging, running single tests

Manually start the MCP server in one terminal, then run tests in another:

```bash
# Terminal 1: Start MCP server (auto-detects free port)
uv run mcp_server

# Or with custom configuration
uv run mcp_server --port 8124 --host 0.0.0.0
```

**Server Output**:
```
🔍 Auto-detected free port: 8123
✅ Updated .env: MCP_SERVER_URL=http://127.0.0.1:8123/sse
Starting MCP server on 127.0.0.1:8123
Available tools: validate_python_code
SSE endpoint: http://127.0.0.1:8123/sse
```

```bash
# Terminal 2: Run main application
uv run src/game_builder_crew/main.py --json snake.json
```

### MCP Server Details (mcp_server.py)

**Location**: `src/game_builder_crew/tools/mcp_server.py`

**Purpose**: Independent HTTP/SSE server that exposes AI agent tools via Model Context Protocol.

**Available Tools**:
- `validate_python_code(code: str) -> str` - Python code syntax and structure validation
  - Syntax validation using `py_compile`
  - AST parsing for code structure verification
  - Timeout protection (10 seconds)
  - Automatic temp file cleanup

**Key Features**:
- 🔌 **Auto Port Detection**: Automatically finds free port starting from 8123
- 📝 **Auto .env Update**: Updates `MCP_SERVER_URL` in `.env` file with actual port
- 🌐 **SSE Transport**: Server-Sent Events for real-time communication
- 🔧 **FastMCP Framework**: Built on `mcp.server.fastmcp` for reliable tool exposure

**Default Configuration**:
- Host: `127.0.0.1`
- Port: `8123` (auto-increments if occupied: 8123 → 8124 → 8125...)
- SSE Endpoint: `http://127.0.0.1:8123/sse`

**Command-Line Options**:
```bash
uv run mcp_server --help

# Options:
# --port PORT         Port to listen on (default: auto-detect from 8123)
# --host HOST         Host to bind to (default: 127.0.0.1)
# --no-env-update     Don't update .env file automatically
```

**Core Functions**:
- `find_free_port(start_port, max_attempts)` - Searches for available port
- `update_env_file(port, host)` - Updates `.env` with actual MCP_SERVER_URL
- `main(argv)` - Server startup with uvicorn

**Startup Behavior**:
1. Parses command-line arguments (port, host, no-env-update flag)
2. If port not specified, calls `find_free_port()` starting from 8123
3. Updates `.env` file with `MCP_SERVER_URL=http://host:port/sse`
4. Creates FastMCP SSE application
5. Sets up routing (/, /sse/, /sse)
6. Starts uvicorn server

**Manual Start Examples**:
```bash
# Auto-detect port and update .env
uv run mcp_server

# Use specific port
uv run mcp_server --port 9000

# Bind to all interfaces
uv run mcp_server --host 0.0.0.0 --port 8123

# Don't update .env file
uv run mcp_server --port 8123 --no-env-update
```

### Troubleshooting MCP

**Error: "Could not connect to MCP server"**
- **Cause**: MCP server is not running
- **Solution**: Start the MCP server in a separate terminal:
  ```bash
  uv run mcp_server
  ```

**Port Already in Use**
- **Auto resolution**: The server automatically searches for the next free port and updates `.env`
  ```bash
  uv run mcp_server
  # Tries 8123 → 8124 → 8125 ... until a free port is found
  ```
- **Manual override**: Specify a fixed port if you need a particular one
  ```bash
  uv run mcp_server --port 9000
  ```

**Tools Not Available**
- **Check**: MCP server logs should show "Available tools: validate_python_code"
- **Verify**: SSE endpoint is accessible at `http://127.0.0.1:8123/sse`

For detailed MCP migration information, see `MCP_MIGRATION_SUMMARY.md`.

## Usage

### 1. main.py - Command Line Interface (Primary Method)

#### Basic Usage

**Generate a game from a test case**:
```bash
python src/game_builder_crew/main.py --json snake.json
# or using short form
python src/game_builder_crew/main.py -j snake.json

# with uv (recommended)
uv run src/game_builder_crew/main.py --json snake.json
```

**List all available test cases**:
```bash
python src/game_builder_crew/main.py --list
# or short form
python src/game_builder_crew/main.py -l
```

#### Output

The command generates a timestamped directory under `test_results/`:

```
test_results/execution_20251007_154232/
├── generated_game.py         # ✅ Ready-to-run Python game
├── game_description.txt       # Input game requirements
├── validation_result.json     # Code quality check results
├── execution_metadata.json    # Execution details + trace_id
├── langfuse_trace.json        # Full AI trace (if Langfuse enabled)
└── README.md                  # Instructions for running the game
```

#### Example Workflow

```bash
# 1. List available games
python src/game_builder_crew/main.py --list

# Output:
# Available test files:
#   - snake.json
#   - pacman_classic.json
#   - tetris.json
#   - space_invaders.json
#   - pacman_simple.json

# 2. Generate a Snake game
python src/game_builder_crew/main.py --json snake.json

# 3. Run the generated game
python test_results/execution_20251007_154232/generated_game.py
```

#### Error Handling

If code validation fails, the system automatically:
1. Detects syntax errors
2. Sends error details to AI for fixing
3. Retries up to 3 times
4. Reports final status

```bash
# Example output with auto-fix:
Validating generated code...
❌ Code validation failed: SyntaxError: invalid syntax
Attempting to fix code with AI...
✅ Code fix successful!
```

### 2. test.py - Automated Batch Testing with MCP Server Management

**Purpose**: Fully automated testing that handles MCP server lifecycle and runs all test cases sequentially.

**🎯 Key Advantage**: No need to manually start/stop MCP server - everything is automated!

**Usage**:
```bash
python test.py
# or with uv
uv run test.py
```

**Environment Variables** (optional):
```bash
# Use specific port (otherwise auto-detects)
MCP_PORT=9000 python test.py

# Use specific host and port
MCP_HOST=0.0.0.0 MCP_PORT=9000 python test.py
```

**What it does**:
1. 🚀 **Starts MCP server** in background (auto-detects free port)
2. ⏳ **Waits for server** to update `.env` file (2 seconds)
3. 📝 **Reads actual port** from `.env` file's `MCP_SERVER_URL`
4. ✅ **Validates port ready** using TCP connection test (30s timeout)
5. 🔗 **Updates environment** variable `MCP_SERVER_URL`
6. 🧪 **Finds all test cases** in `test_cases/*.json`
7. 🔄 **Runs each test** via `main.py --json <file>`
8. 📊 **Reports results** with PASS/FAIL and exit codes
9. 🛑 **Stops MCP server** gracefully (even on Ctrl+C or errors)

**Example Output**:
```
🚀 Starting MCP server: python src/game_builder_crew/tools/mcp_server.py --host 127.0.0.1
⏳ Waiting for MCP server to start...
🔍 Auto-detected free port: 8125
✅ Updated .env: MCP_SERVER_URL=http://127.0.0.1:8125/sse
📝 Detected MCP server port from .env: 8125
⏳ Waiting for MCP server to be ready at 127.0.0.1:8125...
✅ MCP server is ready at http://127.0.0.1:8125
🔗 Using MCP server URL: http://127.0.0.1:8125/sse

Found 5 test files

============================================================
Test 1/5: snake.json
============================================================
## Welcome to the Game Crew
...
✓ [PASS] snake.json

============================================================
Test 2/5: tetris.json
============================================================
...
✓ [PASS] tetris.json

🛑 Stopping MCP server...
✅ MCP server stopped successfully
🎉 Done.
```

**Graceful Shutdown** (handles Ctrl+C):
- First attempts `terminate()` with 10-second timeout
- Falls back to `kill()` if needed
- Always cleans up server process

**Use Cases**:
- ✅ **CI/CD pipeline integration** - single command, no manual steps
- ✅ **Regression testing** - validates all games after code changes
- ✅ **Performance benchmarking** - consistent test environment
- ✅ **Port conflict handling** - auto-detects next available port

### 3. api_server.py - REST API Server

**Purpose**: HTTP API for integration with other services or remote clients.

#### Start the server:
```bash
python src/game_builder_crew/api_server.py
# Server starts on http://localhost:5000
```

#### Make API requests:
```bash
curl -X POST http://localhost:5000/run_game_crew \
  -H "Content-Type: application/json" \
  -d '{"game_description": "Create a simple Tetris game"}'
```

### 4. app.py - Streamlit Web Interface

**Purpose**: Interactive web UI for non-technical users.

#### Start the web interface:
```bash
streamlit run src/game_builder_crew/app.py
# Opens browser at http://localhost:8501
```

#### Features:
- User-friendly text input for game descriptions
- "Generate Game" button
- Real-time code preview
- Error messages and status updates
- No command-line knowledge required

**Use Cases**:
- Demonstrations and presentations
- Non-technical user access
- Quick prototyping and experimentation

## Available Test Cases

The project includes several pre-built game examples in the `test_cases/` directory:
- `snake.json` - Classic Snake game
- `pacman_simple.json` - Simplified Pac-Man
- `pacman_classic.json` - Full-featured Pac-Man
- `tetris.json` - Tetris puzzle game
- `space_invaders.json` - Space Invaders shooter

## Output and Results

Generated games and execution metadata are automatically saved to `test_results/` with timestamped directories containing:
- `generated_game.py` - The generated Python game code
- `game_description.txt` - Original game requirements
- `validation_result.json` - Code validation results
- `execution_metadata.json` - Complete execution information with timing and trace ID
- `langfuse_trace.json` - Complete Langfuse trace data (if tracing enabled)
- `README.md` - Instructions for running the generated game

## Observability

The application includes comprehensive observability features:
- **Execution Metadata**: Detailed logging of generation process
- **Validation Tracking**: Code quality and error analysis
- **Performance Metrics**: Timing and resource usage data
- **Langfuse Tracing**: Full LLM and agent execution tracing (optional)

### Langfuse Tracing (Optional)

The system supports optional Langfuse tracing for detailed observability of AI agent execution:

**Features**:
- Automatic tracing of CrewAI agent executions
- LLM call monitoring (OpenAI API calls)
- Trace retrieval with automatic retry mechanism
- Graceful fallback if Langfuse is unavailable

**Setup**:
1. Install Langfuse dependencies (already included in `pyproject.toml`):
   ```bash
   pip install langfuse>=2.0.0 openinference-instrumentation-crewai openinference-instrumentation-litellm
   ```

2. Set up Langfuse server (see [Langfuse documentation](https://langfuse.com/docs/deployment/local))

3. Configure environment variables in `.env`:
   ```bash
   LANGFUSE_SECRET_KEY=your_secret_key
   LANGFUSE_PUBLIC_KEY=your_public_key
   LANGFUSE_HOST=http://localhost:3001
   ```

4. Run normally - tracing is automatic when configured:
   ```bash
   python src/game_builder_crew/main.py --json snake.json
   ```

**Output Files** (when tracing is enabled):
- `langfuse_trace.json` - Complete trace with all agent and LLM interactions
- `execution_metadata.json` - Includes `trace_id` for linking to Langfuse UI

**Note**: The system works perfectly without Langfuse. If not configured, execution continues normally without tracing

## AI-Powered Error Fixing

The system includes intelligent error correction:
- Automatic code validation after generation
- AI-powered error analysis and fixing
- Multiple retry attempts with progressive improvement
- Fallback mechanisms for robustness

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is open source. Please check the license file for details.

## Support

For issues and questions:
1. Check the existing test cases and documentation
2. Review the execution logs in `test_results/`
3. Open an issue with detailed error information
