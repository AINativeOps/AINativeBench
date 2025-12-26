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

**Key Functions**:
- `run(json_filename)` - Main game generation function
- `validate_generated_code(code)` - Validates Python code syntax
- `fix_code_with_ai(code, error, description)` - AI-powered code fixing
- `load_game_from_json(filename)` - Loads game descriptions from JSON
- `list_available_test_cases()` - Lists available test case files
- `retrieve_and_save_trace(trace_id, dir)` - Retrieves Langfuse traces

**Features**:
- JSON-based game description input (required)
- Automatic code validation with syntax checking
- AI-powered error detection and fixing (up to 3 retries)
- Langfuse tracing integration (optional)
- Detailed execution metadata with timing
- Organized result saving to timestamped directories

**Command-Line Arguments**:
- `--json <filename>` or `-j <filename>` - Specify JSON test case file (required)
- `--list` or `-l` - List all available test case files

### 2. test.py - Batch Testing Script

**Purpose**: Automated testing tool to run all test cases sequentially.

**How it works**:
1. Scans `test_cases/` directory for all `.json` files
2. Executes `main.py --json <file>` for each test case
3. Displays real-time output for each test
4. Reports PASS/FAIL status for each test case

**Usage**: Useful for validating system changes across all game types.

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
   ```
3. Configure environment variables:
   ```bash
   # Create .env file
   OPENAI_API_KEY=your_openai_api_key
   OPENAI_API_BASE=your_api_base_url  # Optional
   MODEL_NAME=gpt-4o                   # Optional
   ```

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

### 2. test.py - Batch Testing (Testing All Games)

**Purpose**: Run all test cases sequentially to validate the system.

**Usage**:
```bash
python test.py
# or with uv
uv run test.py
```

**What it does**:
1. Finds all `.json` files in `test_cases/`
2. Runs `main.py --json <file>` for each
3. Displays real-time progress
4. Reports PASS/FAIL for each test

**Example Output**:
```
=== Testing snake.json ===
## Welcome to the Game Crew
[Langfuse] Tracing enabled
...
[PASS] snake.json

=== Testing tetris.json ===
## Welcome to the Game Crew
...
[PASS] tetris.json
```

**Use Cases**:
- CI/CD pipeline integration
- Regression testing after code changes
- Performance benchmarking across different games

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
