# AINativeBench Evaluation System

Two-layer scoring: **Trajectory Score (T)** evaluates agent workflow correctness, **Result Score (R)** evaluates output quality.

## Data Source

Traces and result files are produced by K8s Jobs running each app's case 001, written to the host via hostPath volume mounts:

```
┌──────────────────────────────────────────────────────────────────────┐
│  K8s Job (one per app)                                                │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │  container: runs case 001                                       │ │
│  │  writes to /app/test_results/<session>/                          │ │
│  │    ├── langfuse_trace.json    ← trace downloaded from Langfuse   │ │
│  │    ├── results.json           ← structured workflow output       │ │
│  │    ├── draft_email.json       ← (Email) generated draft          │ │
│  │    ├── generated_game.py      ← (GameBuilder) generated code     │ │
│  │    ├── html_validation.json   ← (LandingPage) HTML validation    │ │
│  │    └── ...                    ← app-specific output files        │ │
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

## Architecture

```
evaluation/
├── trajectory.py          # Trajectory scoring engine (6 metrics)
├── result.py              # Result scoring adapter
├── scorer.py              # Batch entry point → leaderboard
├── local_trace.py         # Local trace JSON builder (fallback)
├── reference_trace.json   # Reference trace from Langfuse
├── configs/               # GT trajectory configs per app (YAML)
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
├── llm_judge.py           # LLM Judge (GPT-4o, for 5 apps without GT scoring)
├── sql_assistant_scoring.py      # SQL Assistant scoring (inline)
├── landing_page_scoring.py       # Landing Page scoring (HTML quality, heuristic)
└── markdown_validator_scoring.py # Markdown Validator scoring (GT comparison)
```

## Scoring Types

### Trajectory Score (T) — All 8 apps

Six metrics evaluated against ground truth step sequences via LCS:

| Metric | Weight | Description |
|--------|--------|-------------|
| `in_order` | 30% | Ordered coverage (LCS / GT steps) |
| `precision` | 20% | TP / (TP + FP) |
| `recall` | 20% | TP / (TP + FN) |
| `any_order` | 10% | Unordered coverage |
| `exact` | 10% | Exact sequence match |
| `single_tool` | 10% | Critical tool coverage |

### Result Score (R)

| App | Method | Source |
|-----|--------|--------|
| SQL Assistant | GT (embedded) | `score` field in `execution_log.json` |
| Landing Page | GT (heuristic) | `scoring.py` on `html_validation.json` |
| Markdown Validator | GT (comparison) | `scoring.py` against `ground_truth/` |
| Email Responder | LLM Judge | `llm_judge.py` evaluates email quality |
| Recruitment | LLM Judge | `llm_judge.py` evaluates analysis quality |
| Book Writer | LLM Judge | `llm_judge.py` evaluates chapter quality |
| Game Builder | LLM Judge | `llm_judge.py` evaluates code quality |
| Social Media | LLM Judge | `llm_judge.py` evaluates X post quality |

## Usage

### 1. Collect traces from K8s

```bash
# Each app's K8s Job writes output to ~/bench-traces/ via hostPath
ls ~/bench-traces/
# book-writer  email-responder  game-builder  landing-page  markdown-validator  recruitment  social-media  sql-assistant
```

### 2. Organize into RESULTS

```bash
# Map bench-traces to the scorer's expected directory structure:
# <RESULTS_ROOT>/<model>/<variant>/test_results/<session>/

for app in landing-page book-writer recruitment social-media sql-assistant email-responder game-builder markdown-validator; do
  variant=$(see mapping table below)
  session=$(ls ~/bench-traces/$app | head -1)
  mkdir -p ~/RESULTS/DeepSeek-V3-1/$variant/test_results/$session
  cp -r ~/bench-traces/$app/$session/* ~/RESULTS/DeepSeek-V3-1/$variant/test_results/$session/
done
```

Variant mapping (see `result.py` `PROJECT_REGISTRY`):

| bench-traces dir | variant |
|---|---|
| landing-page | `landing_page_generator-A2A` |
| book-writer | `write_a_book_with_flows-A2A` |
| recruitment | `intelligent_recruitment_platform-A2A` |
| social-media | `self_evaluation_loop_flow-A2A` |
| sql-assistant | `SQL_assistant-A2A` |
| email-responder | `email_auto_responder_flow-MCP` |
| game-builder | `game_builder-MCP` |
| markdown-validator | `markdown_validator-MCP` |

### 3. Run scorer

```bash
cd evaluation

# All config in config.yaml, CLI args override
sudo python3 scorer.py --output ./leaderboard.json
```

### 4. Run LLM Judge

```bash
cd scoring

OPENAI_API_KEY="sk-xxx" \
python3 llm_judge.py \
  --config ../evaluation/config.yaml \
  --input-dir ~/RESULTS
```

## Config Format (configs/*.yaml)

```yaml
ground_truth:
  steps:
    - type: "AGENT"
      name_pattern: "Agent Name Pattern"
    - type: "TOOL"
      name_pattern: "tool_name_pattern"
focused_tools:
  - name: "critical_tool_name"
weights:
  in_order: 0.30
  precision: 0.20
  recall: 0.20
  any_order: 0.10
  exact: 0.10
  single_tool: 0.10
```

## Output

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
