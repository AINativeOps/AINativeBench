# Configs

Ground truth trajectory configurations for each benchmark project.

## Files

| File | App |
|------|-----|
| `landing_page_generator.yaml` | LandingPageGenerator |
| `write_a_book_with_flows.yaml` | BookWriter |
| `intelligent_recruitment_platform.yaml` | RecruitmentAssistant |
| `self_evaluation_loop_flow.yaml` | SocialMediaManager |
| `SQL_assistant.yaml` | SQLAssistant |
| `email_auto_responder_flow.yaml` | EmailResponder |
| `game_builder.yaml` | GameBuilder |
| `markdown_validator.yaml` | MarkdownValidator |
| `_template.yaml` | Template for new configs |

## Schema

```yaml
ground_truth:
  steps:
    - type: "AGENT"           # AGENT or TOOL
      name_pattern: "regex"   # matched against step name
focused_tools:
  - name: "tool_name"         # key tools for single_tool metric
weights:
  in_order: 0.30              # sequential coverage (LCS / GT steps)
  precision: 0.20             # TP / (TP + FP)
  recall: 0.20                # TP / (TP + FN)
  any_order: 0.10             # unordered coverage
  exact: 0.10                 # exact match
  single_tool: 0.10           # key tool coverage
```

Used by `evaluation/scorer.py` for trajectory scoring. See `evaluation/README.md` for the full pipeline.
