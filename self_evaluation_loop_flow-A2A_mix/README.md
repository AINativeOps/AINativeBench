# Shakespeare X Post Generator (A2A Architecture)

A CrewAI-based multi-agent system that generates Shakespeare-style X posts (200-280 characters) with iterative quality improvement through self-evaluation. Uses A2A (Agent-to-Agent) architecture for distributed service communication.

## Project Overview

This project demonstrates a production-ready A2A architecture where three independent AI services collaborate to generate, evaluate, and refine Shakespearean-style social media posts. The system iterates based on feedback until validation passes or retry limits are reached.

### Core Architecture

**A2A (Agent-to-Agent) Protocol with HTTP/JSONRPC** provides:
- **Service Independence**: Each service runs as a standalone process
- **Horizontal Scalability**: Scale individual services based on load
- **Fault Isolation**: One service failure doesn't crash the entire system
- **Observability**: Full OpenTelemetry and Langfuse tracing support

### Project Structure

```
self_evaluation_loop_flow-A2A_mix/
├── src/
│   ├── a2a_servers/                # Independent A2A services (HTTP/JSONRPC)
│   │   ├── topic_analyzer/         # Service 1: Topic analysis
│   │   │   ├── __main__.py        # Service entry point
│   │   │   ├── agent.py           # A2A agent wrapper
│   │   │   ├── agent_executor.py  # A2A protocol implementation
│   │   │   ├── topic_analyzer_crew.py  # CrewAI crew logic
│   │   │   └── config/            # Agent and task configurations
│   │   │       ├── agents.yaml
│   │   │       └── tasks.yaml
│   │   ├── content_generator/      # Service 2: Content generation
│   │   │   └── (similar structure)
│   │   └── post_reviewer/          # Service 3: Quality validation
│   │       └── (similar structure)
│   ├── orchestrator/
│   │   └── orchestrator.py         # Workflow coordinator (calls A2A services)
│   ├── tools/
│   │   └── mcp_server.py           # MCP server (provides 7 validation tools)
│   └── shared/
│       ├── types.py                # Shared data models
│       └── server_config.py        # Server configuration utilities
├── test_cases/                     # JSON test case files
├── test_results/                   # Generated posts and metadata
├── logs/                           # Service and orchestrator logs
├── test.py                         # Automated test runner
├── pyproject.toml                  # Dependencies and scripts
└── .env                            # Environment configuration
```

### Workflow

1. **Topic Analysis**: Extracts key insights and creative angles from the topic
2. **Content Generation**: Creates Shakespearean-style post based on topic insights
3. **Quality Evaluation**: Validates character count, structure, style, and tone
4. **Iterative Refinement**: Regenerates content with feedback if validation fails
5. **Result Saving**: Saves validated post or best attempt with metadata

## Installation

### Requirements

- Python >=3.10 <3.14
- uv (recommended) or pip

### Setup

1. Install dependencies:
```bash
# Using uv (recommended)
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync

# Or using pip
pip install -e .
```

2. Configure environment:
```bash
cp .env.example .env
```

3. Add your OpenAI API key to `.env`:
```
OPENAI_API_KEY=your_api_key_here
MODEL_NAME=openai/gpt-4o-mini  # Recommended: supports standard function calling
```

### Model Compatibility

Post Reviewer (AutoGen) works with all models. Non-standard function calling formats (e.g., GPT-5) are automatically fixed.

**Recommended**: `gpt-4o-mini` (standard format, faster, cheaper)

## Usage

### Quick Start: test.py (Recommended)

The simplest way to run the entire system:

```bash
# Run all test cases without detailed logs
python test.py

# Run with detailed logging (recommended for debugging)
python test.py --log
```

**What test.py does:**

1. **Pre-launch Cleanup**: Kills any leftover processes occupying required ports
2. **Service Startup**: Automatically starts 4 services in sequence:
   - MCP Server (port 8150+)
   - Topic Analyzer (port 10001)
   - Content Generator (port 10002)
   - Post Reviewer (port 10003)
3. **Test Execution**: Runs orchestrator for every `.json` file in `test_cases/`
4. **Results Summary**: Displays pass/fail statistics for all test cases
5. **Cleanup**: Gracefully shuts down all services on exit
6. **Logging**: (if `--log`) Saves all logs to `logs/test_run_<timestamp>/`

**Output:**
- Test results: `test_results/run_<timestamp>/`
- Service logs: `logs/test_run_<timestamp>/` (with `--log` flag)

**Use Cases:**
- **Development**: Quick end-to-end testing
- **CI/CD**: Automated testing pipeline
- **Demo**: Show the system working end-to-end

### Manual Mode: Run Services Individually

For development or debugging individual components:

#### Step 1: Start MCP Server

```bash
# Terminal 1: MCP Server
uv run mcp_server
# Wait for: "📡 Server URL: http://127.0.0.1:8150/sse"
```

#### Step 2: Start A2A Services

```bash
# Terminal 2: Topic Analyzer
uv run topic_analyzer_server
# Wait for: "Topic Analyzer A2A server started at http://127.0.0.1:10001"

# Terminal 3: Content Generator
uv run content_generator_server
# Wait for: "Content Generator A2A server started at http://127.0.0.1:10002"

# Terminal 4: Post Reviewer
uv run post_reviewer_server
# Wait for: "Post Reviewer A2A server started at http://127.0.0.1:10003"
```

#### Step 3: Run Orchestrator

```bash
# Terminal 5: Run a single test case
uv run shakespeare_orchestrator test_cases/case_flying_cars.json

# Or use short name (auto-adds .json and test_cases/ prefix)
uv run shakespeare_orchestrator case_flying_cars
```

**When to use Manual Mode:**
- Debugging specific services
- Testing configuration changes
- Developing new features
- Inspecting service logs in real-time

### Available Test Cases

Test cases are located in the `test_cases/` directory:

- `case_flying_cars.json` - Flying cars in the future
- `case_ai_ethics.json` - AI ethics and morality
- `case_climate_change.json` - Climate change and technology
- `case_crypto.json` - Cryptocurrency and blockchain
- `case_social_media.json` - Social media impact

### Creating Custom Test Cases

Create a JSON file in `test_cases/`:

```json
{
  "topic": "Your topic here",
  "description": "Optional description"
}
```

### Output

Results are saved to `test_results/run_<timestamp>/`:

- `x_post.md`: Successfully validated post
- `x_post_failed.md`: Best attempt if validation failed
- `metadata.json`: Run metadata including retry count, duration, and status
- `langfuse_trace.json`: Tracing data (if Langfuse is configured)

## Main Components

### A2A Services

#### Topic Analyzer (Port 10001)
- Analyzes topics and extracts key insights
- Provides creative angles and complexity assessment
- Uses MCP tools: `keyword_extractor`, `topic_complexity_analyzer`

#### Content Generator (Port 10002)
- Generates Shakespeare-style X posts (200-280 characters)
- Incorporates topic insights and iterative feedback
- Creates witty, sarcastic, playful posts with authentic language
- Uses all MCP validation tools for self-checking

#### Post Reviewer (Port 10003)
- Validates posts against strict quality criteria:
  - Character count: 200-280
  - No emojis
  - 1-3-1 structure format
  - Shakespearean style authenticity
  - Sarcastic and playful tone
- Returns structured validation result with feedback

### A2A Service Architecture

Each A2A service follows the same structure:

**Common Components:**
- `__main__.py`: Service entry point, starts HTTP/JSONRPC server
- `agent.py`: A2A agent wrapper (A2AAgent class)
- `agent_executor.py`: A2A protocol executor (handles incoming requests)
- `*_crew.py`: CrewAI crew definition (business logic)
- `config/agents.yaml`: Agent role, goal, backstory
- `config/tasks.yaml`: Task descriptions and expected outputs

**Service-Specific Features:**

**Topic Analyzer (Port 10001)**
- Uses MCP tools: `keyword_extractor`, `topic_complexity_analyzer`
- Returns structured topic insights
- Input: `{"topic": "..."}`
- Output: `{"insights": "..."}`

**Content Generator (Port 10002)**
- Uses all 5 MCP validation tools
- Incorporates topic insights and feedback
- Input: `{"topic": "...", "topic_insights": "...", "feedback": "..."}`
- Output: `{"x_post": "..."}`

**Post Reviewer (Port 10003)**
- AutoGen-based validation
- Returns structured validation result
- Input: `{"x_post": "..."}`
- Output: `{"valid": true/false, "feedback": "..."}`

**Starting Services with Custom Options:**
```bash
# Custom port
uv run topic_analyzer_server --port 20001

# Prevent .env updates
uv run content_generator_server --no-update-env

# Both options
uv run post_reviewer_server --port 20003 --no-update-env
```

### Component Details

#### 1. test.py - Automated Test Runner

**Purpose**: One-command testing and demonstration

**Key Functions:**
- `cleanup_existing_processes()`: Kills processes on required ports
- `start_service(key)`: Starts individual services with health checks
- `run_test_case(case_file)`: Executes orchestrator for a test case
- `main()`: Orchestrates the complete test workflow

**Usage:**
```bash
python test.py           # Run all tests, minimal output
python test.py --log     # Run with detailed logging
python test.py -l        # Short form of --log
```

**Behavior:**
- Waits 6s after MCP server starts (health check)
- Waits 8s after each A2A service starts
- Adds 2s pause between test cases
- Exit code: 0 (all passed) or 1 (any failed)

#### 2. mcp_server.py - Model Context Protocol Server

**Purpose**: Provides validation and analysis tools via MCP protocol

**Tool Categories:**

**Content Validation** (used by Content Generator and Post Reviewer):
- `character_counter_tool`: Validates 200-280 character range
- `emoji_detector_tool`: Detects and flags emojis
- `post_structure_validator`: Validates 1-3-1 structure (4-6 lines)
- `shakespearean_style_detector`: Checks for archaic pronouns, phrases
- `tone_analyzer`: Validates sarcastic and playful tone

**Topic Analysis** (used by Topic Analyzer):
- `keyword_extractor`: Extracts key concepts from topics
- `topic_complexity_analyzer`: Assesses topic complexity

**Key Functions:**
- `find_free_port()`: Auto-detects available port (starting from 8150)
- `update_env_file()`: Updates `.env` with `MCP_SERVER_URL`
- `main()`: Starts FastMCP server with SSE endpoint

**Usage:**
```bash
# Auto-detect port and start
uv run mcp_server

# Specify custom port
uv run mcp_server --port 8200

# Start without updating .env
uv run mcp_server --no-update-env
```

**Output:**
```
🔍 Auto-detected free port: 8150
✅ Updated .env: MCP_SERVER_URL=http://127.0.0.1:8150/sse
🚀 Starting MCP Server for Self-Evaluation Loop Tools
📡 Server URL: http://127.0.0.1:8150/sse
🔧 Tools available: 7 tools
```

#### 3. orchestrator.py - Workflow Coordinator

**Purpose**: Coordinates the three A2A services to execute the complete workflow

**Core Class: `ShakespeareOrchestrator`**

**Key Methods:**
- `call_a2a_agent(url, payload, agent_name)`: HTTP/JSONRPC communication
- `analyze_topic()`: Calls Topic Analyzer service
- `generate_content_with_feedback_loop()`: Calls Content Generator + Post Reviewer in loop
- `save_results(output_dir)`: Saves X post, metadata, and trace data
- `run(topic, output_dir)`: Main workflow entry point

**Workflow Execution:**
```
1. Load test case from JSON file
2. Call Topic Analyzer → get insights
3. Loop (max 5 attempts):
   a. Call Content Generator → get X post
   b. Call Post Reviewer → get validation result
   c. If valid: break
   d. If invalid: use feedback for next attempt
4. Save results to test_results/
5. (Optional) Retrieve Langfuse trace data
```

**Retry Mechanism:**
- **Internal Loop**: Up to 5 content generation attempts
- **Crew-level Retry**: Up to 2 retries if entire workflow fails
- Both configurable via environment variables

**Environment Variables:**
- `OPENAI_API_KEY`: Required
- `MAX_RETRY_COUNT`: Internal loop retries (default: 5)
- `MAX_CREW_RETRIES`: Crew-level retries (default: 2)
- Service URLs (auto-set by A2A servers)

**Usage:**
```bash
# Run single test case
uv run shakespeare_orchestrator test_cases/case_flying_cars.json

# Or use short name
uv run shakespeare_orchestrator case_flying_cars
```

**Output Structure:**
```
test_results/run_<timestamp>/
├── x_post.md              # Validated post (if successful)
├── x_post_failed.md       # Best attempt (if failed)
├── metadata.json          # Run statistics and metadata
└── langfuse_trace.json    # Trace data (if Langfuse enabled)
```

### Service Configuration

Each A2A service has its own configuration files:

**agents.yaml**: Defines agent roles, goals, and backstories
**tasks.yaml**: Defines tasks with descriptions and expected outputs

## Advanced Usage

### Custom Service Ports

```bash
# Specify custom ports
uv run topic_analyzer_server --port 20001
uv run content_generator_server --port 20002
uv run post_reviewer_server --port 20003
```

### Disable Auto .env Updates

```bash
uv run topic_analyzer_server --no-update-env
```

### Custom Configuration

Modify service configurations:
- Edit `src/a2a_servers/*/config/agents.yaml` for agent definitions
- Edit `src/a2a_servers/*/config/tasks.yaml` for task definitions
- Modify crew files (`*_crew.py`) to customize logic and tool usage

## Development

### Project Scripts

Defined in `pyproject.toml`:
- `mcp_server`: Start the MCP server
- `topic_analyzer_server`: Start Topic Analyzer service
- `content_generator_server`: Start Content Generator service
- `post_reviewer_server`: Start Post Reviewer service
- `shakespeare_orchestrator`: Run the orchestrator

### Dependencies

Main dependencies:
- `crewai[tools]`: Multi-agent orchestration framework
- `crewai-tools[mcp]`: MCP integration for crewAI
- `mcp`: Model Context Protocol implementation
- `uvicorn`: ASGI server for A2A services
- `a2a-sdk`: A2A protocol implementation
- `httpx`: HTTP client for async communication
- `python-dotenv`: Environment variable management
- `pydantic`: Data validation
- `langfuse`: LLM tracing (optional)

## Architecture Benefits

### vs Flow Architecture

| Feature | Flow | A2A |
|---------|------|-----|
| **Deployment** | Single process | Multi-process (independent services) |
| **Communication** | Direct function calls | HTTP/JSONRPC |
| **Scalability** | Vertical only | Horizontal (scale individual services) |
| **Fault Isolation** | Single point of failure | Service-level isolation |
| **Observability** | Basic logging | Full trace context (OpenTelemetry + Langfuse) |
| **Team Collaboration** | Monolithic | Parallel development of services |

### When to Use A2A

✅ **Recommended for**:
- Production deployments
- High availability requirements
- Multi-team development
- Need to scale specific services independently
- Require detailed observability

## Troubleshooting

### Common Issues

**Port already in use**:
- Services auto-detect free ports. If issues persist, specify a custom port with `--port`

**Service URLs not found**:
- Ensure all services are running before starting the orchestrator
- Check `.env` file for correct service URLs

**Orchestrator fails immediately**:
- Verify `OPENAI_API_KEY` is set in `.env`
- Check that all A2A services are accessible at the configured URLs
- Ensure MCP server is running

**Service startup fails**:
- Check logs in `logs/` directory if running with `--log`
- Verify Python version is 3.10-3.13
- Ensure all dependencies are installed: `uv sync`

## Observability

### Langfuse Integration (Optional)

To enable LLM tracing with Langfuse:

1. Set up Langfuse (local or cloud)
2. Add to `.env`:
```
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_HOST=http://localhost:3001
```

3. Traces will be automatically saved to `test_results/run_*/langfuse_trace.json`

## Migration from Flow Architecture

This project is a migration from the original Flow-based architecture. Key changes:

1. **Three independent A2A services** instead of embedded crews
2. **HTTP/JSONRPC communication** instead of direct function calls
3. **Orchestrator** instead of Flow decorators
4. **Service-level fault isolation** and independent scaling
5. **Enhanced observability** with OpenTelemetry and Langfuse

For detailed migration documentation, see the migration strategy documents in the parent directory.

## Support

For more information about crewAI and A2A:
- [CrewAI Documentation](https://docs.crewai.com)
- [Google A2A Protocol](https://github.com/google/a2a)
- [MCP Documentation](https://modelcontextprotocol.io)
- [CrewAI GitHub](https://github.com/joaomdmoura/crewai)
- [CrewAI Discord](https://discord.com/invite/X4JWnZnxPb)

## License

This project is part of the crewAI examples collection.

---

**Quick Start Summary**:
```bash
# 1. Install
uv sync

# 2. Configure
cp .env.example .env
# Add your OPENAI_API_KEY to .env

# 3. Run all tests (recommended)
python test.py --log

# 4. Check results
cat test_results/run_*/x_post.md
cat logs/test_run_*/orchestrator_*.log
```
