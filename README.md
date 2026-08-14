# AINativeBench

Eight AI agent benchmark projects deployable on Kubernetes.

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

## Architecture

Each project is a multi-agent workflow deployed as independent Kubernetes services.

**Two integration patterns:**
- **A2A-H** (Agent-to-Agent with Host orchestrator): A host orchestrator calls sub-agent services via the A2A protocol. Each sub-agent runs in its own Deployment. The orchestrator runs as a K8s Job.
- **MCP** (Model Context Protocol): A single agent uses an MCP tool server for external capabilities. The agent and MCP server run as separate Deployments.

**Two-layer scoring** (see `evaluation/`):
- **Trajectory score (T)**: compares agent step sequence against ground truth using LCS-based metrics. Applies to all 8 apps.
- **Result score (R)**: evaluates output quality. GT-based for SQL/LandingPage/MarkdownValidator; LLM-judge for the other 5.

**Deployment flow per project:**
1. `cp k8s/secret.example.yaml k8s/secret.yaml` — fill in API keys
2. `./build.sh` — build Docker images (base + per-service)
3. `./deploy.sh` — apply namespace, configmap, secret, deployments, services
4. `./test.sh [case]` — run a test case (default: 001), outputs to `~/bench-traces/<app>/`

## Quick Start

```bash
cd <project>/

cp k8s/secret.example.yaml k8s/secret.yaml   # edit with your API keys
./build.sh && ./deploy.sh
./test.sh              # default case 001
./test.sh 002          # run case 002
# → output in ~/bench-traces/<app>/
```

## Evaluation

```bash
cd evaluation
sudo python3 scorer.py --output ./leaderboard.json

cd ../scoring
OPENAI_API_KEY="sk-xxx" \
python3 llm_judge.py --config ../evaluation/config.yaml --input-dir ~/RESULTS
```

Config: `evaluation/config.yaml`. See `evaluation/README.md` for the full scoring pipeline.

## Requirements

- Docker 24+, Kubernetes 1.28+, `kubectl`
- OPENAI-compatible API key (e.g. DeepSeek)
- Langfuse instance (for trace collection)
- Python 3.11+
