# Email Auto Responder Flow

An intelligent email processing system powered by [crewAI](https://crewai.com) that analyzes incoming emails and automatically generates professional responses. This multi-agent AI system collaborates to understand email context, classify priorities, and draft appropriate replies.

[中文文档](./README-zh.md)

## 🌟 Features

- **Intelligent Email Analysis**: Automatically classifies emails by priority and type
- **Smart Response Generation**: Creates contextual, professional email drafts
- **Gmail Integration**: Seamless connection with Gmail API for reading and drafting emails
- **Multiple Interfaces**: CLI, Web UI (Streamlit), and REST API
- **Batch Processing**: Process multiple emails sequentially with a single command
- **Advanced Tracing**: Full observability with Langfuse integration
- **Flexible Configuration**: YAML-based agent and task configuration

## 📁 Project Structure

```
email_auto_responder_flow/
├── src/email_auto_responder_flow/
│   ├── main.py              # CLI entry point for processing individual emails
│   ├── api_server.py        # Flask REST API server
│   ├── app.py               # Streamlit web interface
│   ├── crew.py              # CrewAI agent definitions and workflow
│   ├── config/
│   │   ├── agents.yaml      # Agent configurations
│   │   └── tasks.yaml       # Task definitions
│   └── tools/
│       └── email_tool.py    # Gmail API tools
├── test.py                  # Batch processing script
├── credentials.json         # Gmail API credentials (you need to provide)
├── token.json              # Gmail API token (auto-generated)
├── .env                    # Environment variables
└── test_results/           # Execution logs and traces
```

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

### Method 1: CLI - Process Individual Emails (`main.py`)

Process a specific email by index:

```bash
# Process the first email (index 0)
uv run src/email_auto_responder_flow/main.py --email-index 0

# Process the fifth email (index 4)
uv run src/email_auto_responder_flow/main.py --email-index 4

# Process email at index 29
uv run src/email_auto_responder_flow/main.py --email-index 29
```

**Parameters:**
- `--email-index` (Required): 0-based index of the email to process

**Output:**
- Creates a `test_results/session_{timestamp}/` directory containing:
  - `execution_log.json` - Execution metadata, trace ID, duration, status
  - `inbox_email.json` - Original email content
  - `draft_email.json` - Generated response draft
  - `langfuse_trace.json` - Full trace data (if Langfuse is configured)

**Important Notes:**
- Gmail API returns a maximum of 10 emails by default. We've increased this to **100** in the code.
- Email indices are 0-based (first email = 0, second = 1, etc.)
- All-email mode has been disabled for reliability

### Method 2: Batch Processing (`test.py`)

Process all emails in your inbox sequentially:

```bash
uv run test.py
```

**What it does:**
1. Queries Gmail API to get total email count (up to 100)
2. Iterates through each email index (0, 1, 2, ...)
3. Calls `main.py` with each index separately
4. Creates individual `session_{timestamp}` folders for each email
5. Provides a summary of successes and failures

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

### Method 3: REST API (`api_server.py`)

Start the Flask API server:

```bash
uv run src/email_auto_responder_flow/api_server.py
```

The server runs on `http://localhost:5000` with the following endpoints:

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

### Method 4: Web UI (`app.py`)

Start the Streamlit web interface:

```bash
# First, start the API server in one terminal
uv run src/email_auto_responder_flow/api_server.py

# Then, start the Streamlit app in another terminal
uv run streamlit run src/email_auto_responder_flow/app.py
```

The web UI will open at `http://localhost:8501` with an interactive interface to:
- Configure email processing parameters
- Select email index to process
- Set user context and response style
- Monitor processing status in real-time
- View generated responses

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
