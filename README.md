# AINativeBench

Eight AI agent benchmark projects deployable on Kubernetes.

AINativeBench is the first multi-agent benchmark that unifies **logical capability** (task success rate, compliance rate) with **physical performance** (latency, token cost) into a single **composite efficiency dimension**. It covers end-to-end workloads across multiple scenarios, frameworks (CrewAI / LangGraph / AutoGen), and protocols (MCP / A2A), with Langfuse + OpenTelemetry two-layer full-chain observability and a multi-dimensional technical metrics system.

## Background

LLM-based AI Agent applications are moving from experimental prototypes to production. Frameworks like CrewAI, LangGraph, and AutoGen make building multi-agent collaboration systems possible, but the industry lacks a standardized benchmark for evaluating the composite performance of these systems.

Existing evaluation is split across dimensions:

- **Model benchmarks (MLPerf etc.)** measure physical-layer performance (inference speed, throughput) on a single model or operator — "how fast".
- **Capability benchmarks (AgentBench etc.)** measure logical-layer ability (task success rate) on a single agent's algorithm — "can it do it".

Neither answers the core deployment question: does a complete multi-agent system "**do it well, fast, and cheaply**"? AINativeBench builds a benchmark that unifies logical capability and physical performance into a composite efficiency dimension, covering end-to-end workloads across multiple scenarios, frameworks, and protocols, with full-chain observability and a multi-dimensional metrics system.

## Projects

| Project | Type | Scoring |
|---------|------|---------|
| LandingPageGenerator | A2A-H | ground truth |
| BookWriter | A2A-H | LLM judge |
| RecruitmentAssistant | A2A-H | LLM judge |
| SocialMediaManager | A2A-H | LLM judge |
| SQLAssistant | A2A-H | ground truth |
| EmailResponder | MCP | LLM judge |
| GameBuilder | MCP | LLM judge |
| MarkdownValidator | MCP | ground truth |

## Repository Layout

| Directory | Purpose |
|-----------|---------|
| `<Project>-H_A2A-k8s` / `<Project>-MCP-k8s` | 8 benchmark projects, each independently deployable |
| `configs/` | Ground-truth trajectory configs (YAML) for all 8 projects |
| `evaluation/` | Trajectory scoring engine, result-scoring adapter, batch entry, leaderboard |
| `scoring/` | GT rule-based scorers (SQL / LandingPage / MarkdownValidator) and LLM judge |
| `shared/` | Cross-project utilities: Langfuse trace fetch, trace JSON I/O |
| `assets/` | Architecture diagrams and observability architecture diagram |

Each project directory contains:

- `build.sh` / `deploy.sh` / `test.sh` — build, deploy, run a test case
- `Dockerfile.*` — base image + per-service images
- `k8s/` — namespace, configmap, secret.example, deployments, services, orchestrator Job
- `src/` — `orchestrator/`, `a2a_servers/` (per-agent services), `tools/` (MCP server), `shared/`
- `scoring.py` — project-specific scoring logic
- `test_cases/` — `NNN.json` test cases

## Benchmark Scenarios

This benchmark contains 8 typical agent application scenarios, in two collaboration architectures.

### A2A-H architecture (5)

A distributed "orchestrator + specialized agent services" architecture. Agents delegate tasks and aggregate results via the A2A protocol. Each scenario uses different frameworks for different agents (CrewAI, LangGraph, AutoGen), evaluating the impact of framework heterogeneity on system performance.

**BookWriter**: Orchestrator → Outline Generator (AutoGen) → Chapter Writer (CrewAI) → Book Reviewer (LangGraph)

- **Outline Generator**: research analyst + book architect; researches the topic, then produces a full chapter outline and narrative structure
- **Chapter Writer**: professional writer producing a complete, polished chapter in a single writing session (one call per chapter)
- **Book Reviewer**: reviews the complete book for quality, consistency, and coherence across chapters

![BookWriter architecture](./assets/bookwriter-architecture.png)

**LandingPageGenerator**: Orchestrator → Idea Expansion (LangGraph) → Template Selection (AutoGen) → Content Creation (CrewAI)

- **Idea Expansion**: expands and refines the user's raw idea with market research and analysis
- **Template Selection**: picks the most appropriate landing page template based on the idea analysis
- **Content Creation**: generates complete HTML landing page content from the chosen template

![LandingPageGenerator architecture](./assets/landingpage-architecture.png)

**RecruitmentAssistant**: Orchestrator → Job Analysis (LangGraph) → Candidate Evaluation (CrewAI) → Interview Communication (AutoGen)

- **Job Analysis**: HR analyst that parses job requirements into a structured job profile
- **Candidate Evaluation**: systematic evaluator that scores candidates with a structured methodology
- **Interview Communication**: generates interview questions, assessment materials, and communication templates

![RecruitmentAssistant architecture](./assets/recruitment-architecture.png)

**SocialMediaManager**: Orchestrator → Topic Analyzer (LangGraph) → Content Generator (CrewAI) → Post Reviewer (AutoGen)

- **Topic Analyzer**: analyzes the topic and produces insights for X (Twitter) post generation
- **Content Generator**: generates post content from the insights
- **Post Reviewer**: careful reviewer that grasps the post's core message and audits quality

![SocialMediaManager architecture](./assets/socialmedia-architecture.png)

**SQLAssistant**: Orchestrator → SQL Generation (CrewAI) → Compliance Checker (LangGraph) → Result Interpreter (AutoGen)

- **SQL Generation**: converts a natural-language query into a validated SQL query
- **Compliance Checker**: data governance officer ensuring the SQL meets security and compliance standards
- **Result Interpreter**: business analyst translating query results into insights and recommendations

![SQLAssistant architecture](./assets/sqlassistant-architecture.png)

### MCP architecture (3)

A single agent + MCP tool server. The agent invokes external tools via the MCP protocol to complete specific tasks.

**EmailResponder**: a single agent handles email via MCP tools — `fetch_new_emails` pulls new mail, filters and drafts replies, `create_email_draft` writes them back.

![EmailResponder architecture](./assets/emailresponder-architecture.png)

**GameBuilder**: a senior software engineer agent generates game code, validated by the MCP tool `validate_python_code`, forming a generate–validate–fix loop.

![GameBuilder architecture](./assets/gamebuilder-architecture.png)

**MarkdownValidator**: a business analyst + QA specialist agent validates Markdown documents via MCP validate/lint tools against fixed rules.

![MarkdownValidator architecture](./assets/markdownvalidator-architecture.png)

### Scenario diversity

The 8 scenarios cover different agent counts (1–4), framework combinations (single/mixed), communication modes (local-only / all-HTTP), and complexity tiers:

- **Simple validation** (MarkdownValidator): single agent + MCP, fixed rules
- **Content generation** (BookWriter, LandingPage, SocialMedia, GameBuilder): multi-agent creative generation
- **Process decision** (RecruitmentAssistant, EmailResponder): multi-step analysis and decision
- **Data security** (SQLAssistant): multi-stage query with compliance checks, two-layer retry

## System Architecture

### Dual-protocol collaboration

This system uses both MCP and A2A — the first benchmark to cover both protocols simultaneously.

**MCP** (Multi-agent-tool Co-invocation Protocol) handles shared tool co-invocation. Implemented as JSONRPC 2.0 over HTTP/SSE; each MCP tool exposes structured `name`, `description`, and `inputSchema` for model understanding and selection. MCP servers deploy independently and are reusable across projects.

**A2A** (Agent-to-Agent) handles inter-agent state sync, task delegation, and negotiation. Implemented as JSONRPC 2.0 over HTTP (`message/send` method); each A2A server declares its capabilities and interface via `AgentCard`. The orchestrator receives high-level tasks, decomposes them into subtasks, delegates to specialized agents via A2A, and aggregates results. Each agent runs in its own process and port for fault isolation.

**Protocol-layer cost**: running both protocols together is a key scenario for evaluating Agentic AI composite performance — MCP tool-call overhead and A2A inter-service communication overhead together form the protocol-layer cost, which must be measured and compared independently.

### Scoring system

**Two-layer scoring** (see `evaluation/`):

- **Trajectory score (T)**: compares agent step sequence against ground truth using LCS-based metrics. Applies to all 8 projects.
- **Result score (R)**: evaluates output quality. GT-based for SQL/LandingPage/MarkdownValidator; LLM-judge for the other 5.

## Observability

The distributed nature of Agentic AI systems (multi-agent services + MCP tools + A2A communication) makes single-point logging insufficient. This system uses a **Langfuse + OpenTelemetry two-layer observability architecture**.

![Langfuse + OpenTelemetry two-layer observability architecture](./assets/observability-architecture.png)

- **Langfuse layer** (business tracing): creates a Span per workflow step, recording agent decisions, LLM calls (token usage, model, latency), tool call params/results, and business metadata (task ID, retry count, compliance status). Each test case produces one complete Trace, forming a full Span tree from root to leaf.
- **OpenTelemetry layer** (transport context propagation): propagates tracing context via W3C `traceparent` header across A2A HTTP calls; auto-instruments frameworks via `CrewAIInstrumentor` and `LiteLLMInstrumentor`; maintains Langfuse Observation parent-child hierarchy via `x-langfuse-parent-observation-id` header.
- **Cross-service propagation**: orchestrator injects traceparent and obs-id via `inject(headers)`; A2A server extracts and restores via `extract(carrier)`. K8s deployment injects Pod IP, Node Name, Namespace via `OTEL_RESOURCE_ATTRIBUTES`.

### Full-chain Span structure

Each test case produces one complete Langfuse Trace, with Span hierarchy covering every communication boundary:

- **Root Span**: `case_` (test-case anchor)
- **Workflow root**: `_orchestrator`
- **Orchestration Span**: `crew_execution` / `a2a_execution` (with retry markers and metadata)
- **Business step Span**: `generate_outline`, `write_chapters`, `check_compliance`, etc.
- **A2A call Span (client)**: `a2a_call_`, with server_name, URL, HTTP status, etc.
- **Server execution Span**: `_server_execution`
- **Framework auto Span**: CrewAI Agent Task / LangGraph State Update / AutoGen Message, LLM Call (with token stats), Tool Call (with MCP overhead)
- **Memory Span**: `memory_query` / `memory_save` / `memory_retrieval`

### Trace persistence

Each Trace is persisted locally via `langfuse_trace.json` for offline analysis and recomputation. In K8s, traces are also reported to the Langfuse server via OTLP for real-time visualization.

### Runtime Trace Examples

The following are Langfuse Trace screenshots from actual runs of the 8 projects, showing the full-chain Span hierarchy, framework auto-instrumentation, and per-LLM-call token/cost statistics.

**BookWriter** — `outline` (49.8s) → `chapter_writer_server_execution` → Crew kickoff → `Specialized Chapter Research Agent` (33.7s, calls `bocha_websearch_tool` + `extract_keywords`) → `Professional Chapter Content Writer` (25.1s, 5145+2256 tokens). Shows the research-then-write two-agent pattern inside Chapter Writer.

![BookWriter Trace](./assets/bookwriter-trace.png)

**EmailResponder** — `email_auto_responder` (13.6s) → `crew_execution` → `Senior Email Analysis and Classification Specialist` (calls `fetch_new_emails`) → `create_email_draft` → `Expert Professional Email Response Composer`. Shows the MCP fetch → analyze → draft → compose pipeline.

![EmailResponder Trace](./assets/emailresponder-trace.png)

**GameBuilder** — `game_builder_generation` (1m10s) → `Senior Software Engineer` (14.1s) → `Software Quality Control Engineer` (29.8s, calls `validate_python_code`) → `Chief Software Quality Control Engineer` (26.6s). Shows the generate → validate → chief-review loop.

![GameBuilder Trace](./assets/gamebuilder-trace.png)

**LandingPageGenerator** — `expand_ideas` (14.1s, LangGraph agent + `langgraph_store_put/sqlite`) → `select_template` (1.9s, AutoGen `senior_react_engineer`) → `create_content` (26.3s, CrewAI `Landing Page Content Generator`). Shows the LangGraph → AutoGen → CrewAI mixed-framework Span hierarchy.

![LandingPage Trace](./assets/landingpage-trace.png)

**MarkdownValidator** — `markdown_validation` (8.7s, $0.05745) → `crew_execution` → `Requirements Manager` (calls `markdown_validation_tool`). Shows the single-agent + MCP-tool chain with cost attribution.

![MarkdownValidator Trace](./assets/markdownvalidator-trace.png)

**RecruitmentAssistant** — `Recruitment` (45.7s) → `execute` → `job_analysis` (34.3s, LangGraph agent + `ChatOpenAI` + `unified_web_search` + `_should_continue` routing). Shows a LangGraph agent with conditional routing and web-search tools.

![Recruitment Trace](./assets/recruitment-trace.png)

**SocialMediaManager** — `SocialMedia` (32.1s) → `execute` → `topic_analysis` (22.1s, LangGraph agent + `keyword_extractor` + `topic_complexity_analyzer` + `_should_continue`). Shows LangGraph topic analysis with custom tools and routing.

![SocialMedia Trace](./assets/socialmedia-trace.png)

**SQLAssistant** — `test_case_001` (1m21s) → `generate_sql` (12.5s, Crew `Expert SQL Query Generator` + `get_database_schema`/`get_table_sample`/`get_column_stats` + `Senior SQL Code Reviewer`) → `check_compliance` (19.9s) → **business retry 1/2** (`generate_sql` / `check_compliance` retries). Clearly shows the two-layer retry mechanism recorded within a single Trace.

![SQLAssistant Trace](./assets/sqlassistant-trace.png)

## Metrics

This benchmark establishes a multi-dimensional metrics system covering end-to-end efficiency, resource efficiency & cost, and protocol overhead.

### End-to-end efficiency

- **Task success rate**: completed tasks / total tasks, auto-judged by each project's `scoring.py`
- **End-to-end latency**: total time from task receipt to result output, from the Langfuse Trace root Span duration
- **Retry rate**: share of tasks triggering orchestration- or business-layer retries
- **Compliance pass rate**: business-logic validation pass rate, represented by SQLAssistant's `compliance_passed`

### Resource efficiency & cost

- **LLM token usage**: input/output tokens per task, auto-collected by LiteLLMInstrumentor
- **LLM call cost**: token usage × model pricing, auto-attributed by Langfuse

### Protocol overhead

- **MCP tool-call overhead** and **A2A inter-service communication overhead**: together form the protocol-layer cost, measured and compared independently to quantify architecture trade-offs.

## Evaluation Matrix

Each scenario × multiple test cases × multi-dimensional config:

- **Models**: Deepseek, GPT-4o-mini, GPT-4o, Claude Sonnet, etc.
- **Retry strategy**: 0–3 orchestration-layer retries + 0–2 business-layer retries
- **Concurrency**: 1, 2, 4, etc.
- **Framework combination**: CrewAI-only, LangGraph-only, AutoGen-only, mixed

## Scoring Implementation

### Trajectory score (T, all 8 projects)

`evaluation/trajectory.py` computes six LCS-based metrics, weighted into the trajectory score:

| Metric | Weight | Meaning |
|--------|--------|---------|
| in_order | 0.30 | in-order coverage (LCS / GT steps) |
| precision | 0.20 | TP / (TP + FP) |
| recall | 0.20 | TP / (TP + FN) |
| any_order | 0.10 | order-agnostic coverage |
| exact | 0.10 | exact match |
| single_tool | 0.10 | key tool usage |

GT steps are declared in `configs/<app>.yaml` as `type: AGENT/TOOL` + `name_pattern` regex, with optional `focused_tools` and `parent_constraint`.

### Result score (R)

- **GT rule-based** (`scoring/`, no LLM):
  - **SQLAssistant**: 100-point rubric — SQL quality 30 + compliance 30 + execution 20 + interpretation 20; zero tolerance for execution failure, 30% SQL-score penalty if syntax passes but execution fails.
  - **LandingPageGenerator**: comprehensive rule scoring over `html_validation.json`.
  - **MarkdownValidator**: rule scoring against validation result and ground truth.
- **LLM judge** (`scoring/llm_judge.py`): EmailResponder / RecruitmentAssistant / BookWriter / GameBuilder / SocialMediaManager, 30 samples per model, scored by an LLM (gpt-4o / deepseek-chat).

## Deployment & Running

**Per-project deployment flow:**

1. `cp k8s/secret.example.yaml k8s/secret.yaml` — fill in API keys
2. `./build.sh` — build Docker images (base + per-service)
3. `./deploy.sh` — apply namespace, configmap, secret, deployments, services
4. `./test.sh [case]` — run a test case (default: 001), outputs to `~/bench-traces/<app>/`

```bash
cd <project>/

cp k8s/secret.example.yaml k8s/secret.yaml   # edit with your API keys
./build.sh && ./deploy.sh
./test.sh              # default case 001
./test.sh 002          # run case 002
# → output in ~/bench-traces/<app>/
```

**Scoring:**

```bash
cd evaluation
sudo python3 scorer.py --output ./leaderboard.json

cd ../scoring
OPENAI_API_KEY="sk-xxx" \
python3 llm_judge.py --config ../evaluation/config.yaml --input-dir ~/RESULTS
```

Config: `evaluation/config.yaml`. See `evaluation/README.md` for the full scoring pipeline.

**Requirements:**

- Docker 24+, Kubernetes 1.28+, `kubectl`
- OPENAI-compatible API key (e.g. DeepSeek)
- Langfuse instance (for trace collection)
- Python 3.11+

### K8s deployment topology

**A2A-H project** (BookWriter example): 1 namespace + 1 configmap + 1 secret + 1 orchestrator Job + 4 Deployments (mcp-server + outline-generator + chapter-writer + book-reviewer) + 4 Services. Each agent service runs on its own port for fault isolation.

**MCP project** (MarkdownValidator example): 1 namespace + 1 configmap + 1 secret + 1 Job + 1 Deployment (single agent + MCP tool).

All Deployments inject Pod IP / Pod Name / Node Name / Namespace via `OTEL_RESOURCE_ATTRIBUTES`, enabling Trace filtering and aggregation by K8s dimensions.

### Test cases

Each project ships multiple `NNN.json` cases under `test_cases/` (10+), with fields:

- `id` — case ID (e.g. `tc001`)
- `title` / `topic` — task title and topic
- `goal` — high-level task description handed to the orchestrator

`./test.sh [case]` runs a case; output lands in `~/bench-traces/<app>/`, including the full `langfuse_trace.json` Trace.

## Test Verification

### Scope

Testing covered all 8 benchmark projects, focusing on three core metrics:

1. **Architecture integrity**: whether MCP and A2A services start, communicate, and collaborate correctly.
2. **Distributed tracing correctness**: whether each case produces a unique Langfuse Trace, with correct Span hierarchy and properly propagated cross-service Trace Context.
3. **Observability consistency**: whether all 8 projects meet a unified standard on Langfuse import, auto-instrumentation, K8s metadata, and environment variables.

### Pass status

All 8 projects passed infrastructure tests; each project and each test case independently produces a complete Langfuse Trace. Key verification data:

- **MarkdownValidator** (MCP): root Span `markdown_validation` with `crew_execution` retry Span. CrewAI auto-instrumentation produces Agent Task, LLM Call, Tool Call three-level Spans.
- **GameBuilder** (MCP): MCP service up, tool `validate_python_code` available, SSE communication normal. Generate/validate/fix loop Spans complete.
- **EmailResponder** (MCP): MCP service up, tools `fetch_new_emails`, `create_email_draft` available. Full fetch/filter/reply flow Spans.
- **BookWriter** (A2A-H): MCP + Outline Generator + Chapter Writer + Book Reviewer all up. `generate_outline` (AutoGen) → `write_chapters` (CrewAI) → `review_book` (LangGraph) three-level workflow Spans complete.
- **LandingPage** (A2A-H): MCP + Idea Expansion + Template Selection + Content Creation all up. Idea Expansion (LangGraph) → Template Selection (AutoGen) → Content Creation (CrewAI) mixed-framework Spans complete.
- **Recruitment** (A2A-H): MCP + Job Analysis + Candidate Evaluation + Interview Communication all up. Job Analysis (LangGraph) → Candidate Evaluation (CrewAI) → Interview Communication (AutoGen) full workflow.
- **SocialMedia** (A2A-H): MCP + Topic Analyzer + Content Generator + Post Reviewer all up. Topic Analyzer (LangGraph) → Content Generator (CrewAI) → Post Reviewer (AutoGen) full workflow, no errors.
- **SQLAssistant** (A2A-H): MCP + SQL Generation + Compliance Checker + Result Interpreter all up. `generate_sql` → `check_compliance` → `interpret_results` three-stage Spans complete; two-layer retry (orchestration + business) clearly recorded in Trace.

### Distributed tracing verification

**Full-chain Span structure (BookWriter example)**: a single Trace's Span hierarchy covers every communication boundary and agent decision node:

- `book_writing_orchestrator` (workflow root, with session_id, topic, title)
- `generate_outline` (business step) → `a2a_call_outline_generator` (A2A client) → `outline_generator_autogen_execution` (server) → AutoGen Agent Task + LLM Call
- `write_chapters` (business step) → `a2a_call_chapter_writer` × N (once per chapter) → `chapter_writer_server_execution` → CrewAI Agent Task + LLM Call
- `review_book` (business step) → `a2a_call_book_reviewer` → `book_reviewer_server_execution` → LangGraph State Update + LLM Call

Each Span carries complete metadata: A2A call Spans record server_name, URL, payload_keys, http_status; server Spans record agent name and framework type; LLM Spans record token usage.

SQLAssistant adds two-layer retry tracking on top of this base structure: orchestration-layer `a2a_execution retry N` and business-layer `generate_sql retry N`, `check_compliance retry N`, all retry Spans clearly recorded within the same Trace.

**Cross-service Trace Context propagation:**

- **W3C traceparent**: A2A-H orchestrators inject the traceparent header via `inject(headers)`; A2A servers extract it via `extract(carrier)`. SQLAssistant logs show `Propagating trace context to sql_generation: 00---01`, confirming W3C propagation.
- **x-langfuse-parent-observation-id**: all 4 A2A-H orchestrators obtain the current Observation ID via `langfuse.get_current_observation_id()` and inject it as an HTTP header; server middleware extracts it as the upstream parent Observation, maintaining Langfuse Observation hierarchy.
- **K8s metadata injection**: Pod IP, Pod Name, Node Name, Namespace injected via `OTEL_RESOURCE_ATTRIBUTES`, enabling Trace filtering and aggregation by K8s dimensions.

### Code consistency

All 8 projects meet a unified standard on:

- **Langfuse import**: all use direct SDK import
- **Auto-instrumentation**: all enable CrewAIInstrumentor + LiteLLMInstrumentor
- **K8s deployment config**: all include complete OTEL_RESOURCE_ATTRIBUTES
- **crewai version compatibility**: distinct memory-event import paths per project version (0.130–0.203)

### Conclusion

AINativeBench successfully built 8 standardized AI Native application benchmark projects, covering both A2A-H and MCP collaboration architectures and mixed use of CrewAI, LangGraph, and AutoGen. All projects meet a unified standard on observability, containerized deployment, and test entry.

Core verification conclusions:

- Each project and test case independently produces a complete Langfuse Trace, with Span hierarchy covering every node from root to LLM call.
- MCP and A2A dual-protocol communication works correctly; cross-service Trace Context propagation is correct.
- The projects are ready for formal evaluation use.

## Innovations

- **Evaluation dimension**: first to unify physical performance (latency, cost) with logical capability (success rate, compliance rate) into a composite efficiency dimension.
- **Protocol benchmark**: first benchmark covering both MCP and A2A, quantifying and comparing protocol communication overhead.
- **Architecture comparison**: provides horizontal comparison data between A2A-H (distributed) and MCP (centralized), informing Agentic AI architecture selection.
- **Observability**: Langfuse + OpenTelemetry two-layer full-chain tracing covering every Span from HTTP transport to agent decision.
- **Multi-framework mixing**: supports performance evaluation of CrewAI, LangGraph, and AutoGen running mixed within a single system.
