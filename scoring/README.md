# Result Scoring Scripts

## GT-based (规则评分，不需要 LLM)
| App | Script | 评分方式 |
|-----|--------|---------|
| SQL Assistant | `scoring/sql_assistant_scoring.py` | `add_score_to_result(result_data)` 在线调用 |
| Landing Page Generator | `scoring/landing_page_scoring.py` | `calculate_comprehensive_score(html_validation.json)` 后运行 |
| Markdown Validator | `scoring/markdown_validator_scoring.py` | `calculate_score(validation_result, ground_truth)` 后运行 |

## LLM Judge
| Apps | Script | 评分方式 |
|------|--------|---------|
| Email Responder, Recruitment Assistant, Book Writer, Game Builder, Social Media Manager | `scoring/llm_judge.py` | 抽样 30 条/模型，用 LLM (deepseek-chat) 评分 |

## Trajectory Scoring (轨迹评分，所有 8 个 app)
- `trajectory.py` — 核心引擎 (LCS + 六项指标)
- `result.py` — 结果评分适配器
- `scorer.py` — 批量入口
- `configs/` — 8 个 app 的 GT 配置

## 用法
```
cd /<workspace-path>
OPENAI_API_BASE="https://api.deepseek.com" OPENAI_API_KEY="sk-xxx" python3 scorer.py --output ./leaderboard.json
```
