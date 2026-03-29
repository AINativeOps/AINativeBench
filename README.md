# AINativeBench: Benchmarking AI-Native Applications and Agentic Architectures

AINativeBench is a benchmark suite of **end-to-end AI-native application workloads** for evaluating **agentic systems** (multi-agent collaboration, tool use, orchestration, and reliability) under different **system architectures**.

## Table of Contents

- [Motivation](#motivation)
- [Benchmarks Included](#benchmarks-included)
- [Reference Architecture Variants](#reference-architecture-variants)
- [Repository Layout](#repository-layout)
- [Quick Start](#quick-start)
- [Outputs, Scoring, and Tracing](#outputs-scoring-and-tracing)
- [Reproducibility Notes](#reproducibility-notes)
- [Extending AINativeBench](#extending-ainativebench)
- [Citation](#citation)
- [License](#license)
- [Acknowledgements](#acknowledgements)

## Motivation

Modern LLM agents are increasingly embedded into **AI-native software**: systems where agentic workflows are first-class (planning, tool use, self-checking, multi-agent handoffs, and orchestration). However, evaluating such systems requires:

- realistic, executable workloads beyond isolated QA
- a clear separation between **task logic**, **tooling**, and **orchestration**
- support for different deployment paradigms (single-process vs. microservices)
- reproducible harnesses: test cases, runners, scoring, and observability

AINativeBench provides a collection of reference workloads and implementations to support research and engineering on **agentic architectures**, including **MCP tool servers** and **A2A (Agent-to-Agent) microservices**.

## Benchmarks Included

Each benchmark lives in its own folder and is **self-contained** (its own `pyproject.toml`, `uv.lock`, `test_cases/`, `test.py`, and `scoring.py` when applicable).

| Benchmark | What it does | Implementations in this repo |
|---|---|---|
| **SQLAssistant** | Natural language to SQL with schema/tool access, compliance checking, and result interpretation | `SQLAssistant-MCP/`, `SQLAssistant-A2A/`, `SQLAssistant-H_A2A/` |
| **RecruitmentAssistant** | Job analysis → candidate scoring/ranking → interview materials | `RecruitmentAssistant-MCP/`, `RecruitmentAssistant-A2A/`, `RecruitmentAssistant-H_A2A/` |
| **LandingPageGenerator** | Product idea → brief → template selection → production-ready HTML + validation | `LandingPageGenerator-MCP/`, `LandingPageGenerator-A2A/`, `LandingPageGenerator-H_A2A/` |
| **SocialMediaManager** | Generate X posts with a self-evaluation / retry loop and tool-based validation | `SocialMediaManager-MCP/`, `SocialMediaManager-A2A/`, `SocialMediaManager-H_A2A/` |
| **BookWriter** | Outline planning → chapter writing → global review in a multi-agent pipeline | `BookWriter-MCP/`, `BookWriter-A2A/`, `BookWriter-H_A2A/` |
| **MarkdownValidator** | Detect Markdown syntax issues and provide fixes; supports scoring against ground truth | `MarkdownValidator/`, `MarkdownValidator-MCP/` |
| **GameBuilder** | Generate runnable Python games from structured requirements; includes code validation/fixing loop | `GameBuilder/`, `GameBuilder-MCP/` |
| **EmailResponder** | Gmail email triage + response drafting (requires Gmail OAuth credentials) | `EmailResponder/`, `EmailResponder-MCP/` |

Test case counts by series (across all variants):

| Series | Test Cases |
|---|---|
| **BookWriter** | 60 |
| **EmailResponder** | 100 |
| **GameBuilder** | 25 |
| **LandingPageGenerator** | 60 |
| **MarkdownValidator** | 60 |
| **RecruitmentAssistant** | 60 |
| **SQLAssistant** | 60 |
| **SocialMediaManager** | 60 |

Notes:

- Each folder contains a dedicated README with task-specific details.
- Some benchmarks may require external credentials (e.g., Gmail OAuth, web search keys). See each benchmark’s README.

## Reference Architecture Variants

AINativeBench intentionally includes multiple architectural choices for similar workloads.

### 1) Single-process agent workflow

Typical structure:

- `src/<project>/main.py` / `crew.py`: defines agents + tasks
- `src/<project>/tools/`: domain tools
- `test.py`: batch runner

This is useful as a **baseline** for latency/cost and debugging.

### 2) `*-MCP`: Tool server via Model Context Protocol (MCP)

MCP variants usually provide:

- an MCP tool server (often `src/tools/mcp_server.py`) exposing tools over HTTP/SSE
- an adapter layer in the agent runtime to consume those tools
- optional *tool filtering* per agent (principle of least privilege)

This enables **tooling decoupling** and more realistic “agent + tools” deployment.

### 3) `*-A2A`: Microservice-style agents via A2A protocol

A2A variants typically implement:

- an `orchestrator` that coordinates the workflow
- multiple independent A2A servers (e.g., `src/a2a_servers/*/`) speaking JSON-RPC over HTTP
- (optional) a shared MCP tool server for tool access

This supports **fault isolation**, **independent scaling**, and **distributed debugging**.

### 4) `*-H_A2A`: Heterogeneous agent frameworks

Mixed variants demonstrate **cross-framework interoperability** under the same A2A orchestration, e.g. combining:

- CrewAI (crew-based execution)
- LangGraph (state-machine / graph workflows)
- AutoGen (conversational multi-agent patterns)

Exact framework assignment varies by benchmark; see the benchmark README.

## Repository Layout

Top-level layout (simplified):

```
AINativeBench/
├── SQLAssistant-*/
├── RecruitmentAssistant-*/
├── LandingPageGenerator-*/
├── SocialMediaManager-*/
├── BookWriter-*/
├── MarkdownValidator*/
├── GameBuilder*/
└── EmailResponder*/
```

Within each benchmark directory, common sub-structure includes:

- `src/`
  - `orchestrator/` (common in A2A/MCP variants)
  - `a2a_servers/` (A2A variants)
  - `tools/` (MCP server + domain tools)
  - `config/` (agent/task YAMLs in many CrewAI projects)
- `test_cases/` (inputs)
- `test.py` (runner)
- `test_results/` (artifacts produced by runs)
- `logs/` (optional, runner-controlled)

## Quick Start

AINativeBench is a **multi-project** repo: there is no single top-level installation. Pick a benchmark and run it inside its folder.

### Prerequisites

- **Python**: typically `>=3.10,<3.14` (see each benchmark’s `pyproject.toml`)
- **uv** package manager (recommended): https://docs.astral.sh/uv/
- **LLM API key(s)**: most benchmarks require `OPENAI_API_KEY` (and optionally `OPENAI_API_BASE`, `MODEL_NAME`)
- Optional: **Langfuse** for tracing (`LANGFUSE_*`)
- Optional: **Web search API key** (e.g., `BOCHA_API_KEY`) for benchmarks that use search tools

### Example: Run a benchmark (recommended path)

```bash
# 1) Choose a benchmark
cd SQLAssistant-A2A

# 2) Install dependencies
uv sync

# 3) Configure environment
# Create a .env file in the benchmark folder and set at least:
# OPENAI_API_KEY=...

# 4) Run all test cases (most benchmarks)
python test.py

# Optional: enable log capture (supported by several A2A runners)
python test.py --log
```

If a benchmark provides manual mode (e.g., start servers separately), its README will document commands such as:

- `uv run mcp_server`
- `uv run <a2a_server_entrypoint>`
- `python src/orchestrator/orchestrator.py ...`

## Outputs, Scoring, and Tracing

Most benchmarks provide a consistent evaluation story:

- **Test cases**: `test_cases/`
- **Runner**: `test.py` (starts required services if needed)
- **Results**: written under `test_results/` (JSON logs + generated artifacts)
- **Scoring**: implemented in `scoring.py` (task-specific metrics)

Optional observability:

- **Langfuse** + **OpenTelemetry** integration appears in several orchestrators.
- Outputs often include a `trace_id` and may save a `langfuse_trace.json` snapshot.

Important: `logs/` and `test_results/` are gitignored at repo root.

## Memory Features

AINativeBench implements **short-term** and **long-term memory** capabilities for agentic systems to improve context retention and cross-session learning:

### Short-term Memory

- **Implementation**: `BufferedChatCompletionContext` with configurable buffer size (default: 30 messages)
- **Scope**: Within a single conversation/run
- **Purpose**: Maintains recent conversation history to prevent context loss in long interactions
- **Frameworks**: 
  - **LangGraph**: Uses `SqliteSaver` checkpointer for state persistence
  - **AutoGen**: Uses `BufferedChatCompletionContext` for message buffering
  - **CrewAI**: Built-in short-term memory via agent context

### Long-term Memory

- **Implementation**: Vector-based memory using ChromaDB for persistent storage
- **Scope**: Cross-run persistence, shared across all test cases within a project
- **Purpose**: Enables agents to learn from past interactions and retrieve relevant historical context
- **Storage Location**: `<project_root>/.autogen/chroma/` (auto-created, gitignored)
- **Configuration**:
  - Collection name: `project_long_term_memory` (fixed, singleton per project)
  - Retrieval: Top-5 similar memories with 0.4 score threshold
  - Clear control: Set `AUTOGEN_MEMORY_CLEAR=1` to reset memory (default: preserve)

### Framework-specific Implementation

| Framework | Short-term Memory | Long-term Memory | Projects |
|-----------|-------------------|------------------|----------|
| **AutoGen** | `BufferedChatCompletionContext` | `ChromaDBVectorMemory` | BookWriter-H_A2A, LandingPageGenerator-H_A2A, RecruitmentAssistant-H_A2A, SocialMediaManager-H_A2A |
| **LangGraph** | `SqliteSaver` checkpointer | (varies by implementation) | LandingPageGenerator-H_A2A, RecruitmentAssistant-H_A2A, SocialMediaManager-H_A2A |
| **CrewAI** | Built-in agent memory | (varies by implementation) | Multiple benchmarks |

### Dependencies

Memory features require additional dependencies:
- AutoGen projects: `autogen-ext[chromadb]>=0.4.0`
- LangGraph projects: `langgraph-checkpoint-sqlite>=1.0.0`

See each benchmark's `pyproject.toml` for complete dependency specifications.

## Reproducibility Notes

- **LLM nondeterminism**: even with fixed prompts, outputs vary across model versions and sampling settings.
  - For best reproducibility, pin `MODEL_NAME`, set temperature to 0 where supported, and record run metadata.
- **External services**: some tasks require services/credentials (Gmail, web search). These affect both availability and cost.
- **Costs**: running all test cases may incur non-trivial API cost. Start with a small subset if available in the benchmark runner.

## Extending AINativeBench

To add a new workload or a new architectural variant, follow existing patterns:

- Provide a self-contained folder with:
  - `pyproject.toml` + `uv.lock`
  - `README.md`
  - `test_cases/` (+ documentation)
  - `test.py` runner
  - `scoring.py` (recommended)
- Prefer the shared conventions:
  - `src/orchestrator/` for workflow coordination
  - `src/tools/` for MCP tools
  - `src/a2a_servers/` for A2A microservices
- Ensure the runner writes artifacts under `test_results/`.

## Citation

If you use AINativeBench in research, please cite the accompanying paper.

- Citation information is **not included in this repository yet**.
- Recommended: add a `CITATION.cff` and/or a BibTeX entry once the paper is public.

BibTeX template (fill in with final metadata):

```bibtex
@inproceedings{ainativebench,
  title     = {AINativeBench: A Benchmark Suite for AI-Native Applications and Agentic Architectures},
  author    = {TBD},
  booktitle = {TBD},
  year      = {TBD}
}
```

## License

This repository currently **does not include a top-level LICENSE file**.

Before public release as an open-source artifact, please add a license (e.g., MIT/Apache-2.0) and ensure third-party datasets/tools comply with their original licenses.

## Acknowledgements

AINativeBench implementations in this repo make use of (depending on benchmark/variant):

- CrewAI
- Model Context Protocol (MCP)
- A2A (Agent-to-Agent) protocol
- LangGraph
- AutoGen
- Langfuse + OpenTelemetry

See each benchmark folder for concrete dependencies and attributions.
