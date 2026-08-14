# Book Writer

Automated book writing: outline planning, chapter generation, and editorial review.

## Prerequisites

- Docker 24+
- Kubernetes 1.28+
- `kubectl` configured with cluster-admin or namespace-level access
- OpenAI-compatible API key
- Langfuse instance (self-hosted or cloud) for distributed tracing

## Quick Start

```bash
# 1. Create secret from template
cp k8s/secret.example.yaml k8s/secret.yaml
# Edit k8s/secret.yaml: replace placeholder values with real credentials

# 2. Build and deploy
./build.sh && ./deploy.sh

# 3. Run test case
./test.sh [case]  # default: 001
```

Test case `001`: Metaphysical Fantasy novel 'Veil of True Illusion'.


## Configuration

All deploy-time configuration is in `k8s/configmap.yaml` and `k8s/secret.yaml`.
Source code contains no hardcoded credentials, endpoints, or model names.

### k8s/configmap.yaml

| Key | Default | Description |
|-----|---------|-------------|
| `OPENAI_API_BASE` | `https://api.openai.com/v1` | LLM API endpoint |
| `MODEL_NAME` | `openai/gpt-4o` | Model identifier (standard OpenAI format) |
| `OPENAI_MODEL` | `gpt-4o` | Model name sent to API |
| `LANGFUSE_BASE_URL` | `http://<ip>:3000` | Tracing backend |
| `*_A2A_URL` | `http://<service>:<port>` | Internal A2A service endpoints |
| `MCP_SERVER_URL` | `http://mcp-server-service:8123/sse` | MCP tool server |
| `TEMPERATURE` | `0.85` | LLM temperature |
| `XDG_DATA_HOME` | `/tmp/xdg-data` | Embedding cache path |

### k8s/secret.yaml

| Key | Description |
|-----|-------------|
| `OPENAI_API_KEY` | LLM API key |
| `LANGFUSE_PUBLIC_KEY` | Langfuse public key |
| `LANGFUSE_SECRET_KEY` | Langfuse secret key |
| `MODEL_NAME` | Model identifier (overrides ConfigMap) |



## Build and Deploy

```bash
./build.sh          # Build base image + all service images (--no-cache)
./deploy.sh         # Apply ConfigMap, Secret, Deployments, Services; wait for readiness
```

`build.sh` creates images with `imagePullPolicy: Never` for single-node deployments.
For multi-node or registry-based deployment, change `imagePullPolicy` in `k8s/deployment-*.yaml`.

## Services

| Service | Port | Framework |
|---------|------|-----------|
| outline-generator | 11001 | AutoGen |
| chapter-writer | 11002 | CrewAI |
| book-reviewer | 11003 | LangGraph |
| mcp-server | 8123 | FastMCP |

## Test Cases

Test cases are in `test_cases/`. Run a single case:

```bash
./test.sh
```

`test.sh` creates a Kubernetes Job that runs the orchestrator, waits for completion,
and reports success/failure. The job is automatically cleaned up.

Batch execution:

```bash
for case in $(ls test_cases/ | head -5); do
    ./test.sh "$case"
done
```

## Observability

All executions produce a single consolidated Langfuse trace per test case with zero errors.
The trace name matches the project name (`Book Writer`).

Spans include:
- Agent execution input/output
- LLM completion calls (prompt and response)
- Tool calls with parameters and results (via autogen-core instrumentation patch)
- A2A communication metadata on the execution span

The `patch_autogen.py` script (applied at Docker build time) ensures AutoGen framework
spans capture input/output attributes for Langfuse compatibility.

## Trace & Evaluation

Jobs write output to the host via hostPath volume mounts:

```
Container: /app/test_results/<session>/
   ├── langfuse_trace.json    ← Full Langfuse trace
   ├── results.json   ← Output files
   └── ...
       │ hostPath
       ▼
~/bench-traces/book-writer/<session>/
```

Scoring system in `evaluation/`:
- **Trajectory score (T)**: Agent workflow against GT step sequences
- **Result score (R)**: LLM Judge (`llm_judge.py` evaluates chapter quality)

```bash
cd evaluation
sudo python3 scorer.py --models DeepSeek-V3-1
```

## Troubleshooting

**Pods stuck in CrashLoopBackOff**: Check logs with `kubectl logs -n book-writer <pod>`.
Common causes: missing or invalid API key in `secret.yaml`, MCP server unreachable.

**Test job fails with `Unexpected response format`**: The A2A server returned an unexpected
protocol response. Check the agent pod logs for the specific error.

**Test job timeout**: Increase `--timeout` in `test.sh` or check agent pod logs for hung LLM calls.

**Langfuse trace has no errors but spans are empty**: The autogen instrumentation patch
may not have been applied. Rebuild with `--no-cache`: `docker builder prune -f && ./build.sh`.

### Key Features

- 3-stage pipeline: outline → write → review with sequential dependency
- Outline Generator uses AutoGen with web search + keyword extraction tools
- Book Reviewer uses LangGraph with word count, quality, markdown validation tools
- Long-term memory via ChromaDB for outline persistence