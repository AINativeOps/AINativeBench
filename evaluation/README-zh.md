# AINativeBench 评估系统

两层评分：**轨迹分（T）** 评估 agent 工作流正确性，**结果分（R）** 评估输出质量。

## 数据来源

Trace 和结果文件由 K8s Job 运行每个 app 的 case 001 产生，通过 hostPath 写入宿主机：

```
┌──────────────────────────────────────────────────────────────────────┐
│  K8s Job (每个 app 一个)                                              │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │  container: 跑 case 001                                         │ │
│  │  输出到 /app/test_results/<session>/                             │ │
│  │    ├── langfuse_trace.json    ← 从 Langfuse API 下载的轨迹       │ │
│  │    ├── results.json           ← 工作流产出的结构化结果           │ │
│  │    ├── draft_email.json       ← (Email) 生成的邮件草稿           │ │
│  │    ├── generated_game.py      ← (GameBuilder) 生成的游戏代码     │ │
│  │    ├── html_validation.json   ← (LandingPage) HTML 验证报告      │ │
│  │    └── ...                    ← 各 app 特定的输出文件            │ │
│  └────────────────────────────────────────────────────────────────┘ │
│                    │ hostPath volume mount                            │
│                    ▼                                                  │
│  ~/bench-traces/<app>/<session>/                                      │
└──────────────────────────────────────────────────────────────────────┘
                              │
                              ▼
              ┌─────────────────────────────┐
              │  evaluation/                │
              │  scorer.py + llm_judge.py   │──▶ leaderboard.json
              └─────────────────────────────┘
```

## 架构

```
evaluation/
├── trajectory.py          # 轨迹评分引擎（六项指标）
├── result.py              # 结果评分适配器
├── scorer.py              # 批量入口 → leaderboard
├── local_trace.py         # 本地 trace JSON 构建器（兜底）
├── reference_trace.json   # Langfuse 参考 trace
├── configs/               # 各 app 的 GT 轨迹配置（YAML）
│   ├── sql_assistant.yaml
│   ├── landing_page_generator.yaml
│   ├── markdown_validator.yaml
│   ├── email_auto_responder_flow.yaml
│   ├── intelligent_recruitment_platform.yaml
│   ├── write_a_book_with_flows.yaml
│   ├── game_builder.yaml
│   └── self_evaluation_loop_flow.yaml
├── README.md
└── README-zh.md

scoring/
├── llm_judge.py           # LLM 评判（GPT-4o，给无 GT 评分的 5 个 app）
├── sql_assistant_scoring.py      # SQL Assistant 评分（在线调用）
├── landing_page_scoring.py       # Landing Page 评分（HTML 质量，启发式）
└── markdown_validator_scoring.py # Markdown Validator 评分（GT 对比）
```

## 评分类型

### 轨迹分（T）— 全部 8 个 app

六项指标，基于最长公共子序列（LCS）与 ground truth 步骤对比：

| 指标 | 权重 | 说明 |
|------|------|------|
| `in_order` | 30% | 顺序覆盖（LCS / GT 步数） |
| `precision` | 20% | 精确率 = TP / (TP + FP) |
| `recall` | 20% | 召回率 = TP / (TP + FN) |
| `any_order` | 10% | 无序覆盖（不考虑顺序） |
| `exact` | 10% | 完全匹配 |
| `single_tool` | 10% | 关键工具覆盖 |

### 结果分（R）

| App | 方式 | 数据来源 |
|-----|------|---------|
| SQL Assistant | GT（内嵌） | `execution_log.json` 中 score 字段 |
| Landing Page | GT（启发式） | `scoring.py` 评估 `html_validation.json` |
| Markdown Validator | GT（对比） | `scoring.py` 对比 `ground_truth/` |
| Email Responder | LLM 评判 | `llm_judge.py` 评估邮件回复 |
| Recruitment | LLM 评判 | `llm_judge.py` 评估招聘分析 |
| Book Writer | LLM 评判 | `llm_judge.py` 评估章节质量 |
| Game Builder | LLM 评判 | `llm_judge.py` 评估游戏代码 |
| Social Media | LLM 评判 | `llm_judge.py` 评估 X 帖子 |

## 用法

### 1. 从 K8s 收集 trace

```bash
# 各 app 的 K8s Job 已通过 hostPath 将输出写入 ~/bench-traces/
ls ~/bench-traces/
# book-writer  email-responder  game-builder  landing-page  markdown-validator  recruitment  social-media  sql-assistant
```

### 2. 组织 RESULTS 目录

```bash
# 将 bench-traces 映射到 scorer 期望的目录结构
# <RESULTS_ROOT>/<model>/<variant>/test_results/<session>/

for app in landing-page book-writer recruitment social-media sql-assistant email-responder game-builder markdown-validator; do
  variant=$(映射表，见下方)
  session=$(ls ~/bench-traces/$app | head -1)
  mkdir -p ~/RESULTS/DeepSeek-V3-1/$variant/test_results/$session
  cp -r ~/bench-traces/$app/$session/* ~/RESULTS/DeepSeek-V3-1/$variant/test_results/$session/
done
```

variant 映射（见 `result.py` 的 `PROJECT_REGISTRY`）：

| bench-traces 目录 | variant |
|---|---|
| landing-page | `landing_page_generator-A2A` |
| book-writer | `write_a_book_with_flows-A2A` |
| recruitment | `intelligent_recruitment_platform-A2A` |
| social-media | `self_evaluation_loop_flow-A2A` |
| sql-assistant | `SQL_assistant-A2A` |
| email-responder | `email_auto_responder_flow-MCP` |
| game-builder | `game_builder-MCP` |
| markdown-validator | `markdown_validator-MCP` |

### 3. 运行评分器

```bash
cd evaluation

# 所有配置在 config.yaml 中，CLI 参数可覆盖
sudo python3 scorer.py --output ./leaderboard.json
```

### 4. 运行 LLM 评判

```bash
cd scoring

OPENAI_API_KEY="sk-xxx" \
python3 llm_judge.py \
  --config ../evaluation/config.yaml \
  --input-dir ~/RESULTS
```

## 配置格式（configs/*.yaml）

```yaml
ground_truth:
  steps:
    - type: "AGENT"
      name_pattern: "Agent 名称模式"
    - type: "TOOL"
      name_pattern: "工具名称模式"
focused_tools:
  - name: "关键工具名"
weights:
  in_order: 0.30
  precision: 0.20
  recall: 0.20
  any_order: 0.10
  exact: 0.10
  single_tool: 0.10
```

## 输出

```json
{
  "leaderboard": {
    "Landing Page": {
      "DeepSeek-V3-1": {
        "n_sessions": 1,
        "n_traj": 1,
        "n_result": 1,
        "traj_mean": 44.0,
        "result_mean": 41.5,
        "avg_tools": 8.0
      }
    }
  }
}
```
