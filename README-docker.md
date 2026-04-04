# AINativeBench Docker Guide

## Quick Start

### 1. Build the image

```bash
docker build -t ainativebench .
```

### 2. Configure environment

Create a `.env` file in the repo root with your API keys:

```bash
OPENAI_API_KEY=sk-...
OPENAI_API_BASE=https://api.openai.com/v1
MODEL_NAME=gpt-4o
BOCHA_API_KEY=...
LANGFUSE_SECRET_KEY=...
LANGFUSE_PUBLIC_KEY=...
LANGFUSE_HOST=...
```

### 3. Run a benchmark

```bash
# Basic run
docker run --rm --env-file .env ainativebench SQLAssistant-MCP

# Persist test results to host
docker run --rm --env-file .env \
  -v $(pwd)/test_results:/app/test_results \
  ainativebench SQLAssistant-A2A

# Custom command
docker run --rm --env-file .env \
  ainativebench SQLAssistant-A2A uv run python test.py --log

# Run scoring
docker run --rm --env-file .env \
  ainativebench SQLAssistant-MCP uv run python scoring.py
```

### 4. Using docker compose

```bash
PROJECT=SQLAssistant-MCP docker compose run --rm bench
PROJECT=BookWriter-A2A docker compose run --rm bench uv run python test.py --log
```

## Available Projects

```bash
docker run --rm ainativebench --list
```

| Series | Variants |
|---|---|
| SQLAssistant | MCP, A2A, H_A2A |
| RecruitmentAssistant | MCP, A2A, H_A2A |
| LandingPageGenerator | MCP, A2A, H_A2A |
| SocialMediaManager | MCP, A2A, H_A2A |
| BookWriter | MCP, A2A, H_A2A |
| MarkdownValidator | base, MCP |
| GameBuilder | base, MCP |
| EmailResponder | base, MCP |

## Special Cases

### GameBuilder (pygame)

Xvfb virtual framebuffer is started automatically. No extra config needed.

### EmailResponder (Gmail OAuth)

Mount your OAuth credentials into the container:

```bash
docker run --rm --env-file .env \
  -v $(pwd)/credentials.json:/app/credentials.json:ro \
  -v $(pwd)/token.json:/app/token.json:ro \
  ainativebench EmailResponder
```

### A2A variants (multi-process)

A2A benchmarks start MCP server + multiple A2A servers internally via test.py.
Use `network_mode: host` (default in docker-compose) or expose ports 8123, 10001-10003.

## Volumes

| Mount | Purpose |
|---|---|
| `test_results/` | Benchmark output artifacts |
| `logs/` | Runtime logs |
| `.env` | API keys and configuration |
| `credentials.json` | Gmail OAuth (EmailResponder only) |

## Troubleshooting

- **uv sync fails during build**: Check network access. Some deps need git.
- **pygame errors**: Only GameBuilder needs display; Xvfb starts automatically.
- **Port conflicts**: A2A variants use localhost ports. Use `--network host` or ensure ports 8123, 10001-10003 are free.
