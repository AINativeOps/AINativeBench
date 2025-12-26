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
| **SQL Assistant** | Natural language to SQL with schema/tool access, compliance checking, and result interpretation | `SQL_assistant-MCP/`, `SQL_assistant-A2A/`, `SQL_assistant-A2A_mix/` |
| **Intelligent Recruitment Platform** | Job analysis → candidate scoring/ranking → interview materials | `intelligent_recruitment_platform-MCP/`, `intelligent_recruitment_platform-A2A/`, `intelligent_recruitment_platform-A2A_mix/` |
| **Landing Page Generator** | Product idea → brief → template selection → production-ready HTML + validation | `landing_page_generator-MCP/`, `landing_page_generator-A2A/`, `landing_page_generator-A2A_mix/` |
| **Self Evaluation Loop Flow (Shakespeare X Post)** | Generate X posts with a self-evaluation / retry loop and tool-based validation | `self_evaluation_loop_flow-MCP/`, `self_evaluation_loop_flow-A2A/`, `self_evaluation_loop_flow-A2A_mix/` |
| **Book Writing with Flows** | Outline planning → chapter writing → global review in a multi-agent pipeline | `write_a_book_with_flows-MCP/`, `write_a_book_with_flows-A2A/`, `write_a_book_with_flows-A2A_mix/` |
| **Markdown Validator** | Detect Markdown syntax issues and provide fixes; supports scoring against ground truth | `markdown_validator/`, `markdown_validator-MCP/` |
| **Game Builder** | Generate runnable Python games from structured requirements; includes code validation/fixing loop | `game_builder/`, `game_builder-MCP/` |
| **Email Auto Responder Flow** | Gmail email triage + response drafting (requires Gmail OAuth credentials) | `email_auto_responder_flow/`, `email_auto_responder_flow-MCP/` |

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

### 4) `*-A2A_mix`: Heterogeneous agent frameworks

Mixed variants demonstrate **cross-framework interoperability** under the same A2A orchestration, e.g. combining:

- CrewAI (crew-based execution)
- LangGraph (state-machine / graph workflows)
- AutoGen (conversational multi-agent patterns)

Exact framework assignment varies by benchmark; see the benchmark README.

## Repository Layout

Top-level layout (simplified):

```
AINativeBench/
├── SQL_assistant-*/
├── intelligent_recruitment_platform-*/
├── landing_page_generator-*/
├── self_evaluation_loop_flow-*/
├── write_a_book_with_flows-*/
├── markdown_validator*/
├── game_builder*/
└── email_auto_responder_flow*/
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
cd SQL_assistant-A2A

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
