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

## Quick Start

```bash
cd <project>/

cp k8s/secret.example.yaml k8s/secret.yaml   # edit with your API keys
./build.sh && ./deploy.sh
./test.sh
# → output in ~/bench-traces/<app>/
```

## Evaluation

```bash
cd evaluation
sudo python3 scorer.py --output ./leaderboard.json

cd scoring
OPENAI_API_KEY="sk-xxx" \
python3 llm_judge.py --config ../evaluation/config.yaml --input-dir ~/RESULTS
```

Config: `evaluation/config.yaml`.

## Requirements

- Docker 24+, Kubernetes 1.28+, `kubectl`
- OPENAI API key (OpenAI-compatible)
- Langfuse instance
- Python 3.11+
