# AINativeBench

八个 AI agent 基准测试项目，可在 Kubernetes 上部署。

## 项目

| 项目 | 类型 | 评分方式 |
|------|------|----------|
| LandingPageGenerator | A2A-H | ground truth |
| BookWriter | A2A-H | LLM judge |
| RecruitmentAssistant | A2A-H | LLM judge |
| SocialMediaManager | A2A-H | LLM judge |
| SQLAssistant | A2A-H | ground truth |
| EmailResponder | MCP | LLM judge |
| GameBuilder | MCP | LLM judge |
| MarkdownValidator | MCP | ground truth |

## 快速开始

```bash
cd <project>/

cp k8s/secret.example.yaml k8s/secret.yaml   # 编辑填入 API key
./build.sh && ./deploy.sh
./test.sh
# → 输出在 ~/bench-traces/<app>/
```

## 评分

```bash
cd evaluation
sudo python3 scorer.py --output ./leaderboard.json

cd scoring
OPENAI_API_KEY="sk-xxx" \
python3 llm_judge.py --config ../evaluation/config.yaml --input-dir ~/RESULTS
```

配置文件：`evaluation/config.yaml`。

## 环境要求

- Docker 24+、Kubernetes 1.28+、`kubectl`
- OPENAI API key（兼容 OpenAI 格式）
- Langfuse 实例
- Python 3.11+
