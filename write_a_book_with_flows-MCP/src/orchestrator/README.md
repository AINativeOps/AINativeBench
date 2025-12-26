# Orchestrator

The orchestrator coordinates the complete book writing workflow by calling A2A servers via HTTP.

## Overview

The orchestrator implements an HTTP-based A2A protocol architecture for automated book generation. Instead of managing agents directly, it makes HTTP calls to three independent A2A servers (Outline Generator, Chapter Writer, Book Reviewer).

## File: `orchestrator.py`

Main orchestration logic implementing the book writing workflow.

### Class: `BookOrchestrator`

Coordinates workflow execution across three A2A services and MCP tool server.

**Initialization:**
```python
orchestrator = BookOrchestrator(test_case_name="ai_trends_2024")
await orchestrator.run()
```

**Workflow Steps:**

1. **Load Test Case** (`load_test_case`)
   - Reads JSON from `test_cases/` directory
   - Extracts topic, goal, and title

2. **Generate Outline** (`generate_outline`)
   - Calls Outline Generator server
   - Receives 4-8 chapter structure (titles + descriptions)
   - Stores outline for context

3. **Write Chapters** (`write_chapters`)
   - Calls Chapter Writer for each chapter
   - Executes in batches (default: 4 concurrent chapters)
   - Retries failed chapters automatically
   - Stores completed chapters

4. **Review Book** (`review_book`)
   - Calls Book Reviewer with complete book
   - Performs quality assurance checks
   - Stores review report

5. **Save Results** (`save_results`)
   - Creates timestamped run directory
   - Saves complete book as single Markdown file
   - Saves individual chapters in `chapters/` subdirectory
   - Saves metadata JSON with statistics (including trace_id)

6. **Retrieve and Save Trace** (`retrieve_and_save_trace`)
   - Polls Langfuse API for trace data
   - Retries up to 5 times (traces may lag)
   - Saves to `langfuse_trace.json`
   - Creates error file if retrieval fails

### Key Methods

**`call_a2a_agent(server_url, payload, description)`**
- Formats A2A task request
- Sends HTTP POST to A2A server
- Parses response and extracts result
- Creates Langfuse spans for tracing
- Includes error handling and logging

**`generate_outline()`**
- Calls Outline Generator with topic and goal
- Parses JSON response with chapter list
- Logs chapter count and titles

**`write_chapters(chapters, max_concurrent=4)`**
- Processes chapters in batches for reliability
- Implements retry logic for failed chapters
- Tracks progress and logs status
- Returns list of completed chapters

**`save_results(outline, chapters, review)`**
- Combines chapters into complete book
- Generates metadata JSON with statistics
- Saves individual chapter files
- Creates run directory structure


## Usage

### Command Line

```bash
# Run with test case name
uv run book_orchestrator ai_trends_2024

# Available test cases:
# - ai_trends_2024
# - blockchain_basics
# - climate_tech
# - python_web_dev
# - remote_work
```

### Programmatic

```python
import asyncio
from orchestrator.orchestrator import BookOrchestrator

async def main():
    orchestrator = BookOrchestrator("climate_tech")
    await orchestrator.run()

asyncio.run(main())
```

### Automated Testing

```bash
# Run all test cases sequentially
python test.py
```

## Configuration

Orchestrator reads A2A server URLs from environment:

```bash
# .env file (auto-configured by servers)
OUTLINE_GENERATOR_URL=http://localhost:10001
CHAPTER_WRITER_URL=http://localhost:10002
BOOK_REVIEWER_URL=http://localhost:10003
MCP_SERVER_URL=http://127.0.0.1:8123/sse

# Required: OpenAI API
OPENAI_API_KEY=sk-...
MODEL_NAME=gpt-4o-mini

# Optional: Web search
BOCHA_API_KEY=sk-...

# Optional: Langfuse tracing
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_HOST=http://localhost:3001
```

## Output Structure

Each run creates a timestamped directory:

```
test_results/run_YYYYMMDD_HHMMSS/
├── <Book_Title>.md            # Complete book
├── metadata.json              # Book statistics and info (includes trace_id)
├── chapters/                  # Individual chapters
│   ├── 01_Chapter_Title.md
│   ├── 02_Chapter_Title.md
│   └── ...
└── langfuse_trace.json        # Execution trace (if enabled)
```

## Tracing Integration

The orchestrator uses Langfuse for distributed tracing:

**Trace Hierarchy:**
```
book_writing_orchestrator (root span)
├── generate_outline (span)
│   └── A2A call to Outline Generator
│       └── CrewAI execution spans from outline server
├── write_chapters (span)
│   ├── write_single_chapter (span per chapter)
│   │   └── A2A call to Chapter Writer
│   │       └── CrewAI execution spans from chapter server
│   └── ...
└── review_book (span)
    └── A2A call to Book Reviewer
        └── CrewAI execution spans from reviewer server
```

**Trace Contents:**
- All agent execution spans
- LLM calls with prompts and completions
- Tool invocations (web search, keyword extraction, etc.)
- Timing information for each step
- Token usage and costs

Traces are automatically retrieved and saved after workflow completion.

## Error Handling

**Network Errors:**
- HTTP timeouts: 300 seconds per request
- Automatic retry for chapter writing (up to 3 attempts)
- Error messages logged with context

**A2A Server Unavailable:**
- Logs error and exits gracefully
- Provides clear error message about which server failed
- Suggests checking server status

**Partial Chapter Failures:**
- Retries failed chapters automatically
- Logs which chapters failed
- Continues with successful chapters if retries exhausted

**Trace Retrieval:**
- Retries 5 times with 2-second delays
- Saves error details if all retries fail
- Workflow completes even if trace fails
- Creates `no_trace_info.txt` if trace ID is not available

## Concurrent Processing

The orchestrator uses batched concurrent execution:

**Chapter Writing:**
```python
# Process 4 chapters at a time
max_concurrent = 4
for batch in chunk_list(chapters, max_concurrent):
    await asyncio.gather(*[write_chapter(ch) for ch in batch])
```

**Benefits:**
- Faster overall execution
- Controlled resource usage
- Better reliability than full parallelization

**Performance:**
- 8 chapters written in ~5 minutes (batched)
- vs ~15 minutes sequential

## Metadata Structure

The `metadata.json` file contains:

```json
{
  "run_info": {
    "run_id": "run_20251014_191132",
    "session_id": "20251014_191132",
    "start_time": "2025-10-14T19:11:32",
    "end_time": "2025-10-14T19:20:24",
    "test_case": "remote_work"
  },
  "book_info": {
    "title": "The Remote Work Revolution",
    "topic": "Best practices for remote work...",
    "goal": "Provide comprehensive guidance..."
  },
  "statistics": {
    "chapters_count": 8,
    "total_word_count": 9974,
    "avg_chapter_words": 1247,
    "chapter_word_counts": [
      {"chapter": 1, "title": "Introduction", "words": 1234},
      ...
    ]
  },
  "outline": [...],
  "review": "BOOK REVIEW REPORT...",
  "files": {
    "complete_book": "The_Remote_Work_Revolution.md",
    "chapters_directory": "chapters/"
  }
}
```

## Development

### Adding New Workflow Step

```python
async def new_step(self):
    """Add new workflow step."""
    logger.info("Starting new step...")
    
    result = await self.call_a2a_agent(
        NEW_SERVER_URL,
        {
            "input_data": self.data,
            "context": self.context
        },
        "Processing new step"
    )
    
    return result
```

### Modifying Chapter Processing

```python
# Adjust concurrent batch size
async def write_chapters(self, chapters, max_concurrent=8):
    # Increase for faster processing (more resource intensive)
    # Decrease for better reliability (slower)
    ...
```

### Debugging

Enable verbose logging:

```python
import logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
```

View HTTP traffic:
```bash
export HTTPX_LOG_LEVEL=debug
uv run book_orchestrator ai_trends_2024
```

Use test.py with logging:
```bash
python test.py --log
# Check logs/ directory for detailed output
```

### Testing

Mock A2A servers for testing:

```python
# Mock responses
class MockClient:
    async def post(self, url, json=None):
        if "outline" in url:
            return MockResponse({"chapters": [...]})
        elif "chapter" in url:
            return MockResponse({"content": "# Chapter\n\nContent..."})
        elif "reviewer" in url:
            return MockResponse({"review": "Excellent quality"})

orchestrator.client = MockClient()
await orchestrator.run()
```

## Performance Considerations

**Bottlenecks:**
- LLM API rate limits (major factor)
- Network latency (HTTP calls)
- Chapter writing is the longest step (~60% of total time)

**Optimizations:**
- Batched concurrent chapter writing (4 at a time)
- HTTP connection pooling (httpx.AsyncClient with keepalive)
- Long timeouts for LLM operations (300s)
- Automatic retry for transient failures

**Typical Execution Times:**
- Outline Generation: 30-60 seconds
- Chapter Writing: 5-10 minutes (8 chapters, batched)
- Book Review: 1-2 minutes
- **Total**: 6-13 minutes per book

## Comparison: Flow vs Orchestrator

**Traditional CrewAI Flow:**
- Agents run in same process
- Direct method calls between crews
- Tightly coupled
- Single point of failure

**A2A Orchestrator:**
- Agents run in separate processes/containers
- HTTP/A2A protocol communication
- Loosely coupled, independently scalable
- Resilient to individual server failures

## Additional Resources

- Main README for architecture overview
- `../a2a_servers/README.md` for A2A server details
- `../tools/README.md` for MCP tools
- [A2A Protocol Spec](https://github.com/google/a2a)
- [Langfuse Documentation](https://langfuse.com/docs)
