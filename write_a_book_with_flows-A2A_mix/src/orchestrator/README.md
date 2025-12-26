# Orchestrator (Book Writing)

Coordinates the complete book-writing workflow by calling A2A servers via HTTP (JSONRPC over HTTP).

## Overview

The orchestrator replaces the traditional CrewAI Flow pattern with an HTTP-based A2A protocol architecture. Instead of managing agents directly, it makes HTTP calls to independent A2A servers.

## File: `orchestrator.py`

Main orchestration logic implementing the book-writing workflow.

### Class: `BookWritingOrchestrator`

Coordinates workflow execution across three A2A services (Outline → Chapters → Review).

**Initialization:**
```python
orchestrator = BookWritingOrchestrator(test_case_name="python_web_dev")
await orchestrator.run(topic, goal, title)
```

**Workflow Steps:**

1. **Generate Outline** (`generate_outline`)
   - Calls Outline Generator with `topic` and `goal`
   - Parses chapters into `ChapterOutline` list

2. **Write Chapters** (`write_chapters`)
   - Calls Chapter Writer for each chapter (batched, concurrent)
   - Produces `Chapter` list

3. **Review Book** (`review_book`)
   - Calls Book Reviewer with outline, topic/goal/title
   - Stores textual review feedback

4. **Save Results** (`save_results`)
   - Creates `test_results/run_YYYYMMDD_HHMMSS/`
   - Saves combined book `<Title>.md`, individual `chapters/`, and `metadata.json`
   - Retrieves `langfuse_trace.json` (if enabled)

### Key Methods

**`call_a2a_agent(url, payload, agent_name)`**
- Formats JSONRPC request and sends via HTTP POST
- Parses JSONRPC result (message/task artifacts)
- Injects W3C trace headers when tracing is enabled

**`_retrieve_and_save_trace()`**
- Retrieves Langfuse trace by trace_id
- Retries up to 5 times and saves to `langfuse_trace.json`

<!-- (legacy note removed) -->

## Usage

### Command Line

```bash
uv run book_orchestrator <test_case_name>
```

### Programmatic

```python
import asyncio
from orchestrator.orchestrator import BookWritingOrchestrator

async def main():
    orchestrator = BookWritingOrchestrator("python_web_dev")
    await orchestrator.run(topic="Python Web Development", goal="Beginner-friendly", title="Python Web Development: A Complete Guide")

asyncio.run(main())
```

## Configuration

Orchestrator reads A2A server URLs from environment:

```bash
# .env file
OUTLINE_GENERATOR_URL=http://localhost:10001
CHAPTER_WRITER_URL=http://localhost:10002
BOOK_REVIEWER_URL=http://localhost:10003

# Optional: Langfuse tracing
LANGFUSE_SECRET_KEY=sk-...
LANGFUSE_PUBLIC_KEY=pk-...
LANGFUSE_HOST=http://localhost:3001
```

## Output Structure

Each run creates a session directory:

```
test_results/run_YYYYMMDD_HHMMSS/
├── <Book_Title>.md            # Combined book (Markdown)
├── chapters/                  # Individual chapters
├── metadata.json              # Run/book stats and outline
└── langfuse_trace.json        # Full trace (if enabled)
```

## Tracing Integration

The orchestrator uses Langfuse for distributed tracing:

- **Root Span**: `book_writing_orchestrator`
- **Child Spans**: One per A2A server call
  - `a2a_call_outline_generator`
  - `a2a_call_chapter_writer`
  - `a2a_call_book_reviewer`
- **HTTP Spans**: Individual HTTP requests
- **A2A Server Spans**: Nested spans from each server's CrewAI execution

Traces are automatically retrieved and saved after workflow completion.

## Error Handling

**Network Errors:**
- HTTP timeouts: 300 seconds per request
- Retry logic: None (fails fast)
- Error messages logged to console

**A2A Server Unavailable:**
- Logs error and stops workflow
- Recommend retry after checking server status

**Trace Retrieval:**
- Retries 5 times with 2-second delays
- Saves error details if all retries fail
- Workflow continues even if trace fails

## Parallel Processing

The orchestrator uses `asyncio.gather()` for concurrent chapter writing (in batches) to balance speed and reliability. Review runs after all chapters complete.

**Performance:**
- Chapter writing duration depends on topic and model latency
- Batch size (default 4) balances speed and timeout resilience

## Batching Strategy

Chapters are written in configurable batches (default 4) to reduce timeout risks. Each batch is awaited before proceeding to the next.

## Development

### Adding New A2A Call

```python
async def new_step(self):
    """Add new workflow step."""
    for item in self.items:
        response = await self.call_a2a_agent(
            NEW_SERVER_URL,
            {
                "item_id": item.id,
                "data": item.data
            },
            "New Agent"
        )
        # Process response dict
```

### Debugging

Enable verbose logging:

```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

View HTTP traffic:
```bash
# Terminal with orchestrator
export HTTPX_LOG_LEVEL=debug
uv run book_orchestrator python_web_dev
```

### Testing

Test orchestrator without A2A servers (mock mode):

```python
# Mock the HTTP client
orchestrator.client = MockAsyncClient()
await orchestrator.run()
```

## Notes

- Entry point CLI is defined in `pyproject.toml` as `book_orchestrator = "orchestrator.orchestrator:main"`.
- A2A server URLs are auto-updated in `.env` by servers unless `--no-update-env` is passed.

## Performance Considerations

**Bottlenecks:**
- Network latency (HTTP calls)
- LLM API rate limits
- Sequential review step

**Optimizations:**
- Parallel chapter writing (batched)
- HTTP connection pooling (httpx.AsyncClient)
- Long timeouts for LLM operations (300s)

## Additional Resources

- Main README for architecture overview
- `src/a2a_servers/README.md` for A2A server details
- [A2A Protocol Spec](https://github.com/google/a2a)
