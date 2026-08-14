# Shared Utilities

Common modules used across all benchmark projects.

## langfuse_retrieve.py

Retrieves and downloads trace data from a Langfuse instance via its public API.

- `fetch_traces(session_id)` — fetch all traces for a given session
- Requires `LANGFUSE_HOST`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` env vars

## trace_io.py

Reads and writes trace JSON files produced by K8s Jobs.

- `load_trace(path)` — load a `langfuse_trace.json` file
- `save_trace(trace, path)` — write trace to disk
