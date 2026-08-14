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

## 架构

每个项目是一个多 Agent 工作流，部署为独立的 Kubernetes 服务。

**两种集成模式：**
- **A2A-H**（Agent-to-Agent + 宿主编排器）：宿主编排器通过 A2A 协议调用子 Agent 服务。每个子 Agent 运行在独立 Deployment 中，编排器作为 K8s Job 运行。
- **MCP**（Model Context Protocol）：单个 Agent 通过 MCP 工具服务器获取外部能力。Agent 和 MCP 服务器分别运行在独立 Deployment 中。

**两层评分**（见 `evaluation/`）：
- **轨迹分（T）**：基于 LCS 将 Agent 步骤序列与 ground truth 对比，适用于全部 8 个项目。
- **结果分（R）**：评估输出质量。SQL/LandingPage/MarkdownValidator 用规则评分，其余 5 个用 LLM 评判。

**每个项目的部署流程：**
1. `cp k8s/secret.example.yaml k8s/secret.yaml` — 填入 API key
2. `./build.sh` — 构建 Docker 镜像（base + 各服务）
3. `./deploy.sh` — apply namespace、configmap、secret、deployments、services
4. `./test.sh [case]` — 运行测试用例（默认 001），输出到 `~/bench-traces/<app>/`

## 快速开始

```bash
cd <project>/

cp k8s/secret.example.yaml k8s/secret.yaml   # 编辑填入 API key
./build.sh && ./deploy.sh
./test.sh              # 默认用例 001
./test.sh 002          # 运行用例 002
# → 输出在 ~/bench-traces/<app>/
```

## 评分

```bash
cd evaluation
sudo python3 scorer.py --output ./leaderboard.json

cd ../scoring
OPENAI_API_KEY="sk-xxx" \
python3 llm_judge.py --config ../evaluation/config.yaml --input-dir ~/RESULTS
```

配置文件：`evaluation/config.yaml`。完整评分流程见 `evaluation/README-zh.md`。

## 环境要求

- Docker 24+、Kubernetes 1.28+、`kubectl`
- OPENAI API key（兼容 OpenAI 格式，如 DeepSeek）
- Langfuse 实例（用于 trace 收集）
- Python 3.11+
