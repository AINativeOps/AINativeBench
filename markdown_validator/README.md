# Markdown Validator

An intelligent Markdown document syntax checker based on CrewAI, capable of automatically detecting syntax errors and providing modification suggestions.

## Requirements

- Python 3.10 - 3.13
- uv package manager

## Quick Start

### 1. Environment Setup

```bash
# Create virtual environment
uv venv

# Activate environment
source .venv/bin/activate  # Linux/Mac
# or
.venv\Scripts\activate     # Windows

# Install dependencies
uv sync
```

### 2. Configure API Key
Create a `.env` file and add the following configuration:

```env
OPENAI_API_KEY=your_openai_api_key_here
OPENAI_API_BASE=https://api.openai.com/v1
MODEL_NAME=gpt-4

# Langfuse tracing configuration (optional, for execution tracing and performance monitoring)
LANGFUSE_SECRET_KEY=your_secret_key
LANGFUSE_PUBLIC_KEY=your_public_key
LANGFUSE_HOST=http://localhost:3001
```

> **Note**: Langfuse configuration is optional. The program will still run normally without it, just without trace data generation.

## Project Structure

```
.
├── src/markdown_validator/     # Main source code directory
│   ├── main.py               # CLI entrypoint that runs the Crew-based validator
│   ├── crew.py               # CrewAI agent, task, and process configuration
│   ├── app.py                # Streamlit web interface
│   ├── api_server.py         # FastAPI backend used by the web interface
│   └── tools/                # Custom tools directory
│       └── markdownTools.py  # Markdown validation tool wrappers
├── test.py                   # Batch validation script for all files in test_cases/
├── test_cases/               # Sample Markdown files with various formatting issues
├── ground_truth/             # Expected validation results for test cases (for scoring)
├── scoring.py                # Validation result scoring module
├── test_results/             # Output folder auto-created by CLI runs
├── pyproject.toml            # Project dependencies configuration
└── .env.example              # Example environment configuration file
```

## Usage Methods

The project provides three usage methods, choose the one that suits you best:

### Method 1: Command Line (Recommended for Beginners)

Validate a single file:

```bash
uv run src/markdown_validator/main.py your_file.md
```

Experiment with test files:

```bash
uv run src/markdown_validator/main.py test_cases/01_headings.md
```

**How `main.py` works**:

- **Input**: Reads the Markdown path from the first positional argument (`sys.argv[1]`).
- **Execution**: Calls `MarkDownValidatorCrew().crew().kickoff()` defined in `src/markdown_validator/crew.py` to run the CrewAI pipeline.
- **Validation Process**: Uses PyMarkdown API to scan the Markdown file for syntax issues and formats the results.
- **Scoring**: Automatically compares results with ground truth (if available) to calculate accuracy score.
- **Langfuse Tracing**: Automatically creates a trace for each execution, recording detailed information about CrewAI and LLM calls.
- **Artifacts**: Stores per-run metadata under `test_results/<timestamp>_<filename>/`, including:
  - `summary.json` - Execution summary with status and score
  - `execution_info.json` - Execution metadata (contains trace_id)
  - `validation_result.json` - Detailed validation results in JSON format
  - `langfuse_trace.json` - Complete Langfuse trace data (if Langfuse is configured)
- **Console Output**: Displays JSON summary and Langfuse trace ID for quick issue review.

> **Tip**: Delete the timestamped folders inside `test_results/` when you no longer need the previous reports.

**Output Location**: Results are saved in the `test_results/` directory, in a timestamp-named folder.

### Method 2: Web Interface (Recommended for Regular Users)

```bash
streamlit run src/markdown_validator/app.py
```

Visit `http://localhost:8501` and upload files to begin validation.

### Method 3: API Service (Recommended for Developers)

```bash
# Start the API server
python -m src.markdown_validator.api_server
```

API Address: `http://localhost:8000`

- Health Check: `GET /health`
- File Validation: `POST /validate_markdown/`

## Testing and Validation

### Run All Test Cases

```bash
uv run test.py  # or python test.py after activating the virtual environment
```

Running `test.py` iterates over every Markdown file in `test_cases/` (excluding README files), invoking `uv run src/markdown_validator/main.py <file>` for each entry. Expect a separate timestamped folder inside `test_results/` per file. Press `Ctrl+C` to stop early if you encounter long-running model calls.

**How `test.py` works**:
- Scans the `test_cases/` directory for all `.md` files
- Excludes README files to minimize processing cost
- Executes each file through the markdown validator using the same CLI interface
- Displays progress and results for each test case
- Useful for batch testing and evaluation of the validator's performance

### Test Specific Problem Types Individually

```bash
# Test headings formatting
uv run src/markdown_validator/main.py test_cases/01_headings.md

# Test horizontal rules
uv run src/markdown_validator/main.py test_cases/02_horizontal_rules.md

# Test typographic elements
uv run src/markdown_validator/main.py test_cases/03_typographic.md

# Test emphasis formatting
uv run src/markdown_validator/main.py test_cases/04_emphasis.md

# Test blockquotes
uv run src/markdown_validator/main.py test_cases/05_blockquotes.md
```

## Important Notes

### ⚠️ API Key Security
- Don't commit the `.env` file to the code repository
- Ensure the API key is valid and has sufficient credit

### 🔧 Common Issues

**1. Module Import Error**
```bash
# Make sure to run commands from the project root directory
# Ensure the virtual environment is activated
source .venv/bin/activate
```

**2. API Connection Failure**
- Check network connection
- Verify that the API key is correct
- Confirm the API service is available

**3. Web Interface Cannot Connect to Backend**
When using the web interface, you need to run the API server simultaneously:
```bash
# Terminal 1: Start API service
python -m src.markdown_validator.api_server

# Terminal 2: Start web interface
streamlit run src/markdown_validator/app.py
```

### 📊 Output Format

Each execution generates the following files in `test_results/<timestamp>_<filename>/`:

#### 1. `validation_result.json` - Validation Results

Contains:
- `issues`: List of problems, each including line number, column number, description, and severity
- `summary`: Summary of issues

Example:
```json
{
  "issues": [
    {
      "line": 5,
      "column": 1,
      "description": "Missing space after header",
      "severity": "error"
    }
  ],
  "summary": "Found 1 formatting issue that needs to be fixed"
}
```

#### 2. `execution_info.json` - Execution Metadata

Contains execution time, success status, trace ID, and other information:
```json
{
  "input_file": "test_cases/perfect_markdown.md",
  "start_time": "2025-10-06T10:41:32.123456",
  "end_time": "2025-10-06T10:41:45.789012",
  "duration_seconds": 13.67,
  "success": true,
  "trace_id": "76fb745ebeb848d15246582de4942346"
}
```

#### 3. `langfuse_trace.json` - Langfuse Trace Data (Optional)

If Langfuse is configured, contains complete execution tracing information:
- Agent execution process
- LLM call details (input/output, token usage, etc.)
- Tool usage records
- Execution timeline

View detailed execution traces using this file or through the Langfuse UI (access the `LANGFUSE_HOST` configured address).

### 🚀 Performance Tips

- Validating large files may take longer
- Web interface default timeout is 5 minutes
- Recommended file size for validation is under 1MB per session

### 🔍 Langfuse Tracing Feature

The project integrates Langfuse for execution tracing and performance monitoring:

**Features**:
- Automatically traces all CrewAI agent execution processes
- Records LLM call details (input/output, token usage, latency, etc.)
- Provides complete execution timeline and call chain
- Supports retry mechanism to ensure reliable trace data storage

**Configuration**:
1. Add Langfuse configuration to the `.env` file (see configuration instructions above)
2. Ensure Langfuse service is running (local deployment or cloud service)
3. Run the program normally, trace data will be saved automatically

**Viewing Traces**:
- Local file: `test_results/<timestamp>_<filename>/langfuse_trace.json`
- Langfuse UI: Access the configured `LANGFUSE_HOST` address and query using the trace ID

**Fault Tolerance Design**:
- If Langfuse is not configured or the service is unavailable, the program will still run normally
- When trace creation fails, it automatically downgrades to no-tracing mode
- Retry mechanism ensures trace data integrity (up to 5 retries with 2-second intervals)

## Exit Environment

Remember to exit the virtual environment when finished:

```bash
deactivate
```

## Supported Markdown Issue Detection

- Header formatting and hierarchy issues
- Code block syntax errors
- Link formatting problems
- Image syntax errors
- List formatting issues
- Empty line and indentation problems