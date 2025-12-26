# Markdown Validator

A Markdown document syntax checker using CrewAI agents with MCP (Model Context Protocol) architecture. The system uses PyMarkdown for validation and LLM-powered agents for analysis and reporting.

## 🏗️ Architecture

This project uses **MCP SSE (Server-Sent Events) architecture**:

```
┌─────────────────┐       HTTP/SSE        ┌──────────────────┐
│   Main App      │ ◄──────────────────► │   MCP Server     │
│  (main.py)      │    Tool Requests      │  (mcp_server.py) │
└─────────────────┘                       └──────────────────┘
         │                                         │
         │                                         │
         ▼                                         ▼
  CrewAI Agents                         Markdown Validation
  Task Execution                              Tools
```

**Architecture Benefits:**
- Tools are isolated as independent services
- Automatic port detection prevents conflicts
- MCP server can be updated independently

## 📁 Project Structure

```
markdown_validator-MCP/
├── src/markdown_validator/
│   ├── main.py              # Main validation program
│   ├── crew.py              # CrewAI crew configuration (with MCP adapter)
│   ├── app.py               # Web interface (Streamlit)
│   ├── api_server.py        # REST API server
│   ├── tools/
│   │   └── mcp_server.py    # MCP server (provides validation tools)
│   └── config/
│       ├── agents.yaml      # Agent definitions
│       └── tasks.yaml       # Task definitions
├── test.py                  # Automated test runner (manages MCP server)
├── test_cases/              # Test markdown files
└── test_results/            # Validation results output
```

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
# MCP_SERVER_URL will be auto-generated, no need to set manually

# Langfuse Configuration (for execution tracing)
LANGFUSE_SECRET_KEY=your_secret_key
LANGFUSE_PUBLIC_KEY=your_public_key
LANGFUSE_HOST=http://localhost:3001
```

## 🚀 Usage

All usage methods require the MCP server to be running, except `test.py` which manages it automatically.

### Method 1: Automated Testing (Recommended)

**Use case**: Batch validation, CI/CD pipelines

**Description**: `test.py` manages the complete MCP server lifecycle and runs all test cases.

```bash
uv run test.py
```

**Workflow**:
1. Starts MCP server on an available port (auto-detection)
2. Updates `.env` with `MCP_SERVER_URL`
3. Iterates through all `.md` files in `test_cases/`
4. For each file:
   - Invokes `main.py` with the file path
   - Captures validation results
   - Compares with ground truth (if available)
   - Calculates accuracy scores
5. Gracefully stops MCP server

**Output**: Results saved to `test_results/{timestamp}_{filename}/`

### Method 2: Manual Command Line

**Use case**: Single file validation, debugging, development

**Description**: Run MCP server and main program separately for finer control.

#### Terminal 1: Start MCP Server

```bash
uv run mcp_server

# Expected output:
# 🔍 Auto-detected available port: 8150
# ✅ Updated .env file: MCP_SERVER_URL=http://127.0.0.1:8150/sse
# 🚀 Starting MCP server on 127.0.0.1:8150
```

**Keep this terminal running.**

#### Terminal 2: Run Validation

```bash
uv run src/markdown_validator/main.py <path_to_markdown_file>

# Examples:
uv run src/markdown_validator/main.py test_cases/01_headings.md
uv run src/markdown_validator/main.py my_document.md
```

**Output**: Results saved to `test_results/{timestamp}_{filename}/`

---

### Core Components

#### `mcp_server.py`
**Purpose**: Provides markdown validation capabilities as MCP tools

**Key functions**:
- Auto-detects available port (starts from 8150)
- Updates `.env` with `MCP_SERVER_URL`
- Exposes `markdown_validation_tool()` function
- Uses PyMarkdown API for syntax checking

**Command-line options**:
```bash
uv run mcp_server --host 127.0.0.1 --port 8150
```

#### `main.py`
**Purpose**: Main validation orchestrator using CrewAI agents

**Workflow**:
1. Loads markdown file content
2. Reads `MCP_SERVER_URL` from `.env`
3. Initializes CrewAI agents (Validator + Analyzer)
4. Agents use MCP tools to validate syntax
5. Generates structured validation report (JSON)
6. Saves results with execution metadata

**Agents used**:
- **Validator Agent**: Calls MCP validation tool
- **Analyzer Agent**: Interprets results and formats output

**Command-line usage**:
```bash
uv run src/markdown_validator/main.py <markdown_file>
```

#### `test.py`
**Purpose**: Automated test runner with MCP server lifecycle management

**Implementation**:
- Spawns MCP server as subprocess
- Waits for server initialization (port detection)
- Executes all test cases sequentially
- Compares results with ground truth using `scoring.py`
- Terminates server gracefully on completion

**Command-line usage**:
```bash
uv run test.py
```

### Method 3: Web Interface

**Use case**: Non-technical users, interactive validation

#### Terminal 1: Start MCP Server
```bash
uv run mcp_server
```

#### Terminal 2: Start Web Interface
```bash
streamlit run src/markdown_validator/app.py
```

Access at `http://localhost:8501`

### Method 4: API Service

**Use case**: System integration, programmatic access

#### Terminal 1: Start MCP Server
```bash
uv run mcp_server
```

#### Terminal 2: Start API Server
```bash
python -m src.markdown_validator.api_server
```

**Endpoints**:
- `GET /health` - Health check
- `POST /validate_markdown/` - Submit file for validation

## 🧪 Testing

### Automated Test Suite

```bash
uv run test.py
```

Runs all 62 test cases from `test_cases/` directory, covering:
- Basic markdown elements (headings, lists, code blocks, links, images)
- Complex nested structures
- Real-world document patterns
- GitHub README and blog post styles

### Manual Testing

Requires MCP server running:

```bash
# Terminal 1
uv run mcp_server

# Terminal 2
uv run src/markdown_validator/main.py test_cases/01_headings.md
uv run src/markdown_validator/main.py test_cases/55_comprehensive_basic.md
```

## ⚙️ Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | Required | Your OpenAI API key |
| `OPENAI_API_BASE` | `https://api.openai.com/v1` | API endpoint |
| `MODEL_NAME` | `gpt-4` | LLM model to use |
| `MCP_SERVER_URL` | Auto-generated | MCP server URL (set by `mcp_server.py`) |
| `MCP_HOST` | `127.0.0.1` | MCP server host (optional) |
| `MCP_PORT` | Auto-detect | MCP server port (optional) |
| `LANGFUSE_SECRET_KEY` | Optional | Langfuse secret key for tracing |
| `LANGFUSE_PUBLIC_KEY` | Optional | Langfuse public key for tracing |
| `LANGFUSE_HOST` | `http://localhost:3001` | Langfuse server URL |

### Custom Port Configuration

If you need to specify a port:

```bash
# Start MCP server on custom port
uv run mcp_server --port 9000

# Or use environment variable
MCP_PORT=9000 uv run mcp_server
```

The MCP server will automatically update `.env` file with the correct URL.

## Important Notes

### ⚠️ API Key Security
- Don't commit the `.env` file to the code repository
- Ensure the API key is valid and has sufficient credit

### 🔧 Common Issues

**1. "Could not connect to MCP server"**

**Solution**: Make sure MCP server is running first

```bash
# Terminal 1: Start MCP server
uv run mcp_server

# Terminal 2: Run your command
uv run src/markdown_validator/main.py your_file.md
```

**2. Port 8123 already in use**

**Solution**: The MCP server automatically detects and uses an available port

```bash
# MCP server will automatically try 8124, 8125, etc.
uv run mcp_server

# Output will show actual port:
# 🔍 Auto-detected available port: 8124
# ✅ Updated .env file: MCP_SERVER_URL=http://127.0.0.1:8124/sse
```

**3. Module Import Error**
```bash
# Make sure to run commands from the project root directory
# Ensure the virtual environment is activated
source .venv/bin/activate
```

**4. API Connection Failure**
- Check network connection
- Verify that the API key is correct
- Confirm the API service is available

**5. MCP server not stopping**

If MCP server doesn't stop gracefully:
```bash
# Find and kill the process
lsof -i :8123  # Find PID
kill -9 <PID>  # Force kill

# Or kill all Python processes (use with caution)
pkill -f mcp_server
```

### 📊 Output Format

Validation results are in JSON format, containing:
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

### 📈 Execution Tracing with Langfuse

The project includes **Langfuse integration** for comprehensive execution tracing and observability.

**What gets traced:**
- CrewAI agent execution flow
- LLM API calls and responses
- Tool invocations
- Execution timing and performance metrics

**Output files** (saved in `test_results/{timestamp}_{filename}/`):
- `execution_info.json` - Includes trace_id for linking to Langfuse UI
- `langfuse_trace.json` - Complete trace data (if retrieval succeeds)
- `langfuse_trace_error.txt` - Error details if trace retrieval fails
- `no_trace_info.txt` - Created when tracing is unavailable

**Benefits:**
- 🔍 Debug complex agent workflows
- 📊 Monitor LLM performance and costs
- 🐛 Identify bottlenecks and errors
- 📝 Audit complete execution history

**Setup:**
1. Install Langfuse server (or use cloud version)
2. Configure environment variables in `.env`
3. Traces are automatically captured during execution
4. View traces in Langfuse UI using the trace_id from `execution_info.json`

**Note:** Langfuse is optional. If not configured, the application will continue to work normally without tracing.

### 🚀 Performance Notes

- Large files may require more processing time
- Web interface timeout: 5 minutes
- MCP server connection timeout: 30 seconds
- Recommended file size: < 1MB

## 🛠️ Development

### Running Components Separately

```bash
# Terminal 1: MCP Server
uv run mcp_server --port 8150

# Terminal 2: Main Application
uv run src/markdown_validator/main.py test_cases/your_file.md
```

### CI/CD Integration

```bash
uv run test.py  # Automated server management
```

### Adding New Test Cases

1. Add `.md` file to `test_cases/`
2. (Optional) Create ground truth in `ground_truth/{filename}.json`
3. Run `uv run test.py` to validate

## 📚 Additional Resources

- **`START_HERE.md`**: Quick start guide for MCP architecture
- **`MIGRATION_SUMMARY.md`**: Details about MCP migration
- **`TEST_PY_DESIGN_PATTERN.md`**: Test automation pattern documentation

## Exit Environment

Remember to exit the virtual environment when finished:

```bash
deactivate
```

## Validation Capabilities

The validator detects issues using PyMarkdown rules:

- Header formatting and hierarchy
- Code block syntax
- Link and image formatting
- List structure and indentation
- Line spacing and whitespace
- Blockquote formatting
- Table structure

Refer to [PyMarkdown documentation](https://github.com/jackdewinter/pymarkdown) for complete rule set.

## License

MIT License

## Contributing

Contributions welcome. Submit pull requests with test cases.