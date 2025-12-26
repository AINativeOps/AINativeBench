# Email Auto Responder Flow

An intelligent email processing system powered by [crewAI](https://crewai.com) that analyzes incoming emails and automatically generates professional responses. This multi-agent AI system collaborates to understand email context, classify priorities, and draft appropriate replies.

[中文文档](./README-zh.md)

## 🌟 Features

- **Intelligent Email Analysis**: Automatically classifies emails by priority and type
- **Smart Response Generation**: Creates contextual, professional email drafts
- **Gmail Integration**: Seamless connection with Gmail API for reading and drafting emails
- **MCP Architecture**: SSE-based tool management using Model Context Protocol
- **Auto Port Detection**: MCP server automatically finds available ports and updates configuration
- **Multiple Interfaces**: CLI, Web UI (Streamlit), and REST API
- **Batch Processing**: Fully automated MCP server management, single command for all emails
- **Advanced Tracing**: Full observability with Langfuse integration
- **Flexible Configuration**: YAML-based agent and task configuration

## 📁 Project Structure

email_auto_responder_flow/
├── src/email_auto_responder_flow/
│   ├── main.py              # CLI entry point for processing individual emails
│   ├── api_server.py        # Flask REST API server
│   ├── app.py               # Streamlit web interface
│   ├── crew.py              # CrewAI agent definitions and workflow (uses MCP adapter)
│   ├── config/
│   │   ├── agents.yaml      # Agent configurations
│   │   └── tasks.yaml       # Task definitions
│   └── tools/
│       ├── mcp_server.py    # MCP server (SSE protocol, auto port detection)
│       └── email_tool.py    # [DEPRECATED] Legacy hardcoded tools
├── test.py                  # Batch processing script (auto-manages MCP server)
├── credentials.json         # Gmail API credentials (you need to provide)
├── token.json              # Gmail API token (auto-generated)
├── .env                    # Environment variables (MCP_SERVER_URL auto-updated)
├── test_results/           # Execution logs and traces
├── MIGRATION_SUMMARY.md    # MCP architecture migration details
└── QUICK_START.md          # Quick start guide
```

### Core Files Explained

#### 🔧 **mcp_server.py** - MCP Tool Server
Independent tool server providing Gmail tools via SSE (Server-Sent Events) protocol:
- **Auto port detection**: Finds available ports from 8123-8132
- **Auto .env update**: Updates `MCP_SERVER_URL` on startup
- **Exposes three tools**: `fetch_new_emails`, `create_email_draft`, `get_gmail_thread`
- **CLI arguments**: Supports `--host` and `--port` customization

#### 📝 **main.py** - Single Email Processing
CLI tool for processing individual emails:
- **Required parameter**: `--email-index` specifies email index (0-based)
- **MCP connection**: Auto-connects to MCP server for tools
- **Lifecycle management**: Uses context managers for proper MCP connection cleanup
- **Output**: Generates three files: `execution_log.json`, `inbox_email.json`, `draft_email.json`

#### 🔄 **test.py** - Batch Automation
Fully automated batch email processing script:
- **Auto-starts** MCP server subprocess
- **Port synchronization**: Reads actual port from `.env` and validates availability
- **Batch processing**: Processes all inbox emails sequentially
- **Auto-shutdown**: Gracefully stops MCP server (two-phase: terminate → kill)
- **Zero manual operation**: No need to manually start/stop MCP server

#### 🎭 **crew.py** - CrewAI Workflow
Defines AI agent collaboration workflow:
- **MCPServerAdapter**: Uses MCP adapter to dynamically fetch tools
- **Environment reload**: Auto-reads latest `MCP_SERVER_URL`
- **Two agents**: Email analyzer and response generator
- **Three tasks**: Fetch emails, analyze & classify, generate responses

## 🚀 Installation

### Prerequisites

- Python >=3.10 <3.14
- Gmail account with API access
- OpenAI API key
- (Optional) Langfuse for tracing

### Step 1: Install UV

This project uses [UV](https://docs.astral.sh/uv/) for dependency management:

```bash
pip install uv
```

### Step 2: Install Dependencies

```bash
crewai install
```

Or using uv directly:

```bash
uv sync
```

### Step 3: Configure Environment Variables

Copy `env.example` to `.env` and fill in your credentials:

```bash
cp env.example .env
```

Required environment variables:

```bash
# OpenAI Configuration (Required)
OPENAI_API_BASE=https://api.chatanywhere.tech/v1
OPENAI_API_KEY=sk-MJD2BLXdGS1xSAjvlGAZN2sJvoIsKzOH1UxTKxV3j2NoAYcC
MODEL_NAME=openai/gemini-2.5-flash-nothinking

# Gmail Configuration (Required)
MY_EMAIL=your.email@gmail.com

# Langfuse Tracing (Optional)
LANGFUSE_SECRET_KEY=sk-lf-6ddbd6c0-15be-44a9-b520-846c49e3efd7
LANGFUSE_PUBLIC_KEY=pk-lf-7e0dacc3-09c5-44f0-a795-162aeded62b2
LANGFUSE_HOST=http://localhost:3001

# Bocha Search API (Optional)
BOCHA_API_KEY=your_bocha_api_key
```

### Step 4: Setup Gmail API

1. Visit [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select an existing one
3. Enable the Gmail API
4. Create OAuth 2.0 credentials (Desktop app)
5. Download credentials as `credentials.json` and place in project root
6. First run will open a browser for OAuth authorization
7. `token.json` will be auto-generated after authorization

Detailed guide: [Gmail API Quickstart](https://developers.google.com/gmail/api/quickstart/python)

## 📖 Usage

### ⚠️ **Important: About MCP Server**

This project uses **MCP (Model Context Protocol) SSE architecture** for tool management. Depending on your use case, the MCP server startup method differs:

- **Batch Processing (test.py)**: ✅ **Fully automated**, no manual operation needed
- **Single Email Processing (main.py)**: ⚠️ Requires manual MCP server startup
- **Web UI**: ⚠️ Requires manual MCP server and API server startup

---

### Method 1: Batch Processing - **Recommended** ⭐

**The simplest way, fully automated!**

```bash
# One command to process all emails, MCP server managed automatically
uv run test.py
```

**Automated execution flow:**
1. 🚀 Auto-starts MCP server
2. 🔍 Auto-detects available port (8123-8132)
3. 📝 Auto-updates `MCP_SERVER_URL` in `.env`
4. ⏳ Validates port readiness (TCP connection test)
5. 🔗 Updates runtime environment variables
6. 📧 Processes all inbox emails sequentially
7. 🛑 Auto-gracefully shuts down MCP server

**Environment variable support:**
```bash
# Custom host
MCP_HOST=0.0.0.0 uv run test.py

# Specify port (will auto-switch if busy)
MCP_PORT=9000 uv run test.py
```

**Example output:**
```
🚀 Starting MCP server: python src/email_auto_responder_flow/tools/mcp_server.py --host 127.0.0.1
⏳ Waiting for MCP server to start...
📝 Detected MCP server port from .env: 8124
⏳ Waiting for MCP server to be ready at 127.0.0.1:8124...
✅ MCP server is ready at http://127.0.0.1:8124
🔗 Using MCP server URL: http://127.0.0.1:8124/sse

============================================================
📧 Email Auto Responder - Batch Processing
============================================================
⏰ Started at: 2025-10-07 14:36:00

🔍 Searching for emails with filter: in:inbox
📊 Total emails found: 30
📊 Emails from others: 30

🚀 Starting to process 30 emails...
...
============================================================
📊 Batch Processing Summary
============================================================
✅ Successfully processed: 28/30
❌ Failed: 2/30
⏰ Completed at: 2025-10-07 14:40:22
============================================================

🛑 Stopping MCP server...
✅ MCP server stopped successfully
🎉 Done.
```

---

### Method 2: Manual MCP Server Startup

**For: Single email processing, development debugging**

#### Step 1: Start MCP Server

```bash
# Terminal 1: Start MCP server (keep running)
uv run mcp_server

# Or use full path
uv run src/email_auto_responder_flow/tools/mcp_server.py
```

**Server startup output:**
```
🔍 Auto-detected free port: 8124
✅ Updated .env: MCP_SERVER_URL=http://127.0.0.1:8124/sse
🚀 Starting Email Tools MCP Server...
📍 Host: 127.0.0.1
🔌 Port: 8124
🔗 SSE Endpoint: http://127.0.0.1:8124/sse
📧 Tools: fetch_new_emails, create_email_draft, get_gmail_thread
INFO:     Uvicorn running on http://127.0.0.1:8124 (Press CTRL+C to quit)
```

**Custom port:**
```bash
# Specify port (will auto-switch if busy)
uv run mcp_server --port 9000

# Specify host and port
uv run mcp_server --host 0.0.0.0 --port 9000
```

#### Step 2: Process Individual Emails

```bash
# Terminal 2: Process specific emails
# Ensure MCP server is running!

# Process first email (index 0)
uv run src/email_auto_responder_flow/main.py --email-index 0

# Process fifth email (index 4)
uv run src/email_auto_responder_flow/main.py --email-index 4

# Process email at index 29
uv run src/email_auto_responder_flow/main.py --email-index 29
```

**Parameter explanation:**
- `--email-index` (required): Email index to process (0-based)
  - Index 0 = first email
  - Index 1 = second email
  - Max index = total emails - 1

**Output:**

Each execution generates **three core files** in `test_results/session_{timestamp}/`:

1. **execution_log.json** - Execution summary
   ```json
   {
     "timestamp": "2025-10-07T14:34:46",
     "start_time": "2025-10-07T14:34:46",
     "end_time": "2025-10-07T14:35:36",
     "duration_seconds": 50.23,
     "email_index": 0,
     "success": true,
     "error": null,
     "trace_id": "594701a6824813093e427546dbf32fa8"
   }
   ```

2. **inbox_email.json** - Received email content
   ```json
   {
     "email_id": "199956fc5a5b122c",
     "thread_id": "199956fc5a5b122c",
     "sender": "someone@example.com",
     "subject": "Project inquiry",
     "date": "2025-10-07 14:00:00",
     "snippet": "Hi, I'm interested in your services...",
     "email_index": 0
   }
   ```

3. **draft_email.json** - Generated reply draft
   ```json
   {
     "email_id": "199956fc5a5b122c",
     "thread_id": "199956fc5a5b122c",
     "recipient": "someone@example.com",
     "subject": "Re: Project inquiry",
     "body": "Dear Client,\n\nThank you for reaching out...",
     "response_type": "inquiry_response"
   }
   ```

4. **langfuse_trace.json** (optional) - Full trace data
   - Only generated when Langfuse is configured
   - Contains complete AI execution trace

**Important notes:**
- Gmail API returns max 10 emails by default, we've increased to **100 emails**
- Email indices are 0-based (first = 0, second = 1, etc.)
- All-email mode disabled for reliability
- **Must start MCP server first**, or you'll get connection errors

---

### Method 3: Web UI - Streamlit Interface

**Requires three terminals:**

```bash
# Terminal 1: Start MCP server
uv run mcp_server

# Terminal 2: Start Flask API server
uv run src/email_auto_responder_flow/api_server.py

# Terminal 3: Start Streamlit UI
uv run streamlit run src/email_auto_responder_flow/app.py
```

Then visit `http://localhost:8501` for the web interface:
- 📝 Configure email processing parameters
- 🎯 Select email index to process
- 👤 Set user context and response style
- ⏱️ Monitor processing status in real-time
- 📄 View generated responses

**Example Output:**
```
============================================================
📧 Email Auto Responder - Batch Processing
============================================================
⏰ Started at: 2025-10-06 10:51:40

🔍 Searching for emails with filter: in:inbox
📊 Total emails found: 30
📊 Emails from others: 30

🚀 Starting to process 30 emails...

------------------------------------------------------------
📬 Processing email 1/30 (index: 0)
------------------------------------------------------------
✅ Email 1 processed successfully

...

============================================================
📊 Batch Processing Summary
============================================================
✅ Successfully processed: 28/30
❌ Failed: 2/30
⏰ Completed at: 2025-10-06 11:15:33
============================================================
```

---

### Method 4: REST API - Flask Service

**Requires two terminals:**

```bash
# Terminal 1: Start MCP server
uv run mcp_server

# Terminal 2: Start Flask API server
uv run src/email_auto_responder_flow/api_server.py
```

API server runs on `http://localhost:5000` with the following endpoints:

#### `POST /process_emails`

Process a specific email via API.

**Request:**
```bash
curl -X POST http://localhost:5000/process_emails \
  -H "Content-Type: application/json" \
  -d '{
    "time_filter": "in:inbox",
    "user_context": "John Doe, AI Engineer at tech company",
    "response_style": "Professional",
    "auto_create_drafts": true,
    "email_index": 0
  }'
```

**Parameters:**
- `time_filter` (string, default: "in:inbox"): Gmail search query
- `user_context` (string, **required**): User information for personalized responses
- `response_style` (string, default: "Professional"): Response tone (Professional/Casual/Formal/Friendly)
- `auto_create_drafts` (boolean, default: true): Create Gmail drafts automatically
- `email_index` (integer, **required**): Email index to process (0-based, >= 0)

**Response:**
```json
{
  "status": "success",
  "result": "...",
  "configuration": {
    "time_filter": "in:inbox",
    "response_style": "Professional",
    "auto_create_drafts": true,
    "email_index": 0
  },
  "duration_seconds": 45.23
}
```

#### `GET /health`

Health check endpoint.

```bash
curl http://localhost:5000/health
```

**Response:**
```json
{
  "status": "healthy",
  "service": "Email Auto Responder API"
}
```

---

## 🏗️ MCP Architecture

### What is MCP?

**MCP (Model Context Protocol)** is a standardized protocol for communication between AI applications and tool services. This project uses **SSE (Server-Sent Events)** transport.

### Architecture Benefits

- **Separation of Concerns**: Tools run in independent server process
- **Reusability**: MCP server can be shared across multiple applications
- **Scalability**: Server can be distributed or containerized
- **Hot Reloading**: Update tools without restarting main application
- **Language Agnostic**: Tools can be implemented in any language supporting MCP

### Components

**MCP Server** (`mcp_server.py`):
- Runs on `http://127.0.0.1:8123/sse` by default
- Exposes three tools: `fetch_new_emails`, `create_email_draft`, `get_gmail_thread`
- Uses FastMCP framework with SSE transport
- Independent process that must be started before main application (unless using test.py)

**MCP Client** (in `crew.py`):
- Uses `MCPServerAdapter` to connect to MCP server
- Manages connection lifecycle with context managers
- Automatically discovers available tools from server
- Handles connection errors gracefully

### Connection Flow

```
Main Application → MCPServerAdapter → HTTP/SSE → MCP Server → Gmail API
```

### Environment Variables

```bash
# MCP Server URL (auto-updated)
MCP_SERVER_URL="http://127.0.0.1:8124/sse"

# Optional: Custom host and port
MCP_HOST=127.0.0.1
MCP_PORT=8124
```

## 🤖 AI Agents & Workflow

The system uses two specialized AI agents:

### 1. Email Analyzer Agent
**Role:** Senior Email Analysis and Classification Specialist  
**Responsibilities:**
- Fetch emails using Gmail API
- Analyze email content and context
- Classify priority (high/medium/low)
- Determine if response is needed
- Extract key information

### 2. Email Responder Agent
**Role:** Professional Email Response Specialist  
**Responsibilities:**
- Generate contextual responses
- Match user's communication style
- Create professional drafts
- Handle various email types (inquiry, request, notification, etc.)

### Workflow

```
1. Fetch Email → 2. Analyze & Classify → 3. Generate Response → 4. Create Draft
```

Each task is defined in `config/tasks.yaml` and agents are configured in `config/agents.yaml`.

## 🏗️ MCP Architecture

This project uses **Model Control Protocol (MCP) with SSE (Server-Sent Events)** for tool management, providing a robust and scalable architecture.

### Architecture Benefits

- **Separation of Concerns**: Tools run in an independent server process
- **Reusability**: MCP server can be shared across multiple applications
- **Scalability**: Server can be distributed or containerized
- **Hot Reloading**: Update tools without restarting the main application
- **Language Agnostic**: Tools can be implemented in any language

### Components

**MCP Server** (`mcp_server.py`):
- Runs on `http://127.0.0.1:8123/sse` by default
- Exposes three tools: `fetch_new_emails`, `create_email_draft`, `get_gmail_thread`
- Uses FastMCP framework with SSE transport
- Independent process that must be started before the main application

**MCP Client** (in `crew.py`):
- Uses `MCPServerAdapter` to connect to the MCP server
- Manages connection lifecycle with context managers
- Automatically discovers available tools from the server
- Handles connection errors gracefully

### Connection Flow

```
Main Application → MCPServerAdapter → HTTP/SSE → MCP Server → Gmail API
```

### Environment Variables

```bash
# Optional: Override default MCP server URL
MCP_SERVER_URL=http://127.0.0.1:8123/sse
```

### Troubleshooting

**Problem: Cannot connect to MCP server**
- Solution: Ensure MCP server is running (`uv run mcp_server`)
- Check `.env` file for correct `MCP_SERVER_URL`
- Verify port is not blocked by firewall

**Problem: Port already in use**
- Solution: MCP server **automatically handles this**
- Automatically finds next available port (8124, 8125, etc.)
- Automatically updates `.env` file
- No manual intervention needed!

**Problem: Tools not discovered by agents**
- Check MCP server startup logs show tool registration
- Verify `mcp_adapter.tools` returns expected tools
- Ensure server and client use compatible MCP versions

---

## 📊 Langfuse Tracing

Every execution is automatically traced for observability:

### Features
- **Automatic Instrumentation**: CrewAI and LiteLLM calls tracked
- **Detailed Logs**: Agent reasoning, tool usage, LLM interactions
- **Performance Metrics**: Token usage, latency, costs
- **Error Tracking**: Full stack traces for debugging

### Output Files

Each execution creates a timestamped session folder:

```
test_results/session_20251006_105140/
├── execution_log.json      # Execution summary
├── inbox_email.json        # Original email
├── draft_email.json        # Generated response
└── langfuse_trace.json     # Full trace data
```

**execution_log.json** example:
```json
{
  "timestamp": "2025-10-06T10:51:40",
  "start_time": "2025-10-06T10:51:40",
  "end_time": "2025-10-06T10:52:25",
  "duration_seconds": 45.23,
  "email_index": 0,
  "success": true,
  "error": null,
  "trace_id": "abc123..."
}
```

**inbox_email.json** example:
```json
{
  "email_id": "18f3a2b1c4d5e6f7",
  "thread_id": "18f3a2b1c4d5e6f7",
  "sender": "client@example.com",
  "subject": "Project inquiry",
  "date": "2025-10-06 09:30:00",
  "snippet": "Hi, I'm interested in your services...",
  "email_index": 0
}
```

**draft_email.json** example:
```json
{
  "email_id": "18f3a2b1c4d5e6f7",
  "thread_id": "18f3a2b1c4d5e6f7",
  "recipient": "client@example.com",
  "subject": "Re: Project inquiry",
  "body": "Dear Client,\n\nThank you for reaching out...",
  "response_type": "inquiry_response"
}
```

## ⚙️ Configuration

### Agent Configuration (`config/agents.yaml`)

Customize agent behavior, goals, and backstory:

```yaml
email_analyzer:
  role: "Senior Email Analysis and Classification Specialist"
  goal: "Analyze and classify emails efficiently..."
  backstory: "Expert in email triage..."
```

### Task Configuration (`config/tasks.yaml`)

Define task workflows and expected outputs:

```yaml
fetch_emails_task:
  description: "Fetch emails from Gmail..."
  expected_output: "Formatted email data..."
  agent: email_analyzer
```

## 🔧 Troubleshooting

### Gmail API Issues

**Problem:** "Error: Email index 10 out of range. Total emails: 10"  
**Solution:** The default `max_results` is 10. We've updated `email_tool.py` and `test.py` to fetch up to 100 emails. If you have more than 100, increase this value in the code.

**Problem:** Gmail API credentials error  
**Solution:** 
1. Ensure `credentials.json` is in the project root
2. Delete `token.json` and re-authenticate
3. Check that Gmail API is enabled in Google Cloud Console

### Langfuse Connection Issues

**Problem:** Trace not saved  
**Solution:**
1. Verify Langfuse is running: `curl http://localhost:3001/api/public/health`
2. Check `.env` has correct `LANGFUSE_HOST`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_PUBLIC_KEY`
3. Traces may take a few seconds to propagate - the system retries up to 5 times

### API Server Issues

**Problem:** Streamlit can't connect to Flask  
**Solution:** Ensure `api_server.py` is running before starting `app.py`

## 📚 Advanced Usage

### Custom Email Filters

Modify the `time_filter` parameter to use Gmail search syntax:

```bash
# Emails from specific sender
--time-filter "from:boss@company.com"

# Unread emails only
--time-filter "is:unread"

# Emails with attachments
--time-filter "has:attachment"

# Combine filters
--time-filter "in:inbox is:unread after:2025/10/01"
```

### Extending the System

1. **Add new tools**: Edit `tools/email_tool.py`
2. **Add agents**: Edit `config/agents.yaml` and `crew.py`
3. **Modify workflow**: Edit `config/tasks.yaml`

## 📄 License

This project is provided as-is for educational and commercial use.

## 🤝 Support

For questions or issues:
- [CrewAI Documentation](https://docs.crewai.com)
- [CrewAI GitHub](https://github.com/joaomdmoura/crewai)
- [CrewAI Discord](https://discord.com/invite/X4JWnZnxPb)

---

**Powered by CrewAI, OpenAI, and Gmail API**
