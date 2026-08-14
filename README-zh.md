# AINativeBench

八个 AI agent 基准测试项目，可在 Kubernetes 上部署。

AINativeBench 是首个将**逻辑能力**（任务成功率、合规率）与**物理性能**（延迟、Token 成本）统一到**综合效能维度**的多智能体基准测试系统，覆盖多场景、多框架（CrewAI / LangGraph / AutoGen）、多协议（MCP / A2A）的端到端工作负载，提供 Langfuse + OpenTelemetry 双层全链路可观测性与多维技术指标体系。

## 背景

当前，基于大语言模型的 AI Agent 应用正从实验原型走向生产环境。CrewAI、LangGraph、AutoGen 等框架使得构建多智能体协作系统成为可能，但业界缺乏标准化的基准测试框架来评估这些系统的综合性能。

现有评测体系存在明显的维度分裂：

- **MLPerf 等模型评测**关注物理层性能（推理速度、吞吐量），评测对象为单一模型或算子，回答"跑多快"。
- **AgentBench 等能力评测**关注逻辑层能力（任务成功率），评测对象为单一 Agent 的算法逻辑，回答"能否做"。

两者均无法回答实际部署中的核心问题：一个完整的多智能体系统到底"**做得好不好、快不快、省不省**"。AINativeBench 的目标是构建将逻辑能力与物理性能统一到综合效能维度的基准测试系统，覆盖多场景、多框架、多协议的端到端工作负载，提供全链路可观测性和多维度技术指标体系。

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

## 仓库结构

| 目录 | 说明 |
|------|------|
| `<Project>-H_A2A-k8s` / `<Project>-MCP-k8s` | 8 个基准测试项目，各自独立可部署 |
| `configs/` | 8 个项目的 ground truth 轨迹配置（YAML） |
| `evaluation/` | 轨迹评分引擎、结果评分适配器、批量入口、排行榜 |
| `scoring/` | GT 规则评分脚本（SQL / LandingPage / MarkdownValidator）与 LLM judge |
| `shared/` | 跨项目共享工具：Langfuse trace 拉取、trace JSON 读写 |
| `assets/` | 架构图与可观测性架构图 |

每个项目目录包含：

- `build.sh` / `deploy.sh` / `test.sh` — 构建、部署、运行测试用例
- `Dockerfile.*` — base 镜像 + 各服务镜像
- `k8s/` — namespace、configmap、secret.example、deployments、services、orchestrator Job
- `src/` — `orchestrator/`、`a2a_servers/`（各 Agent 服务）、`tools/`（MCP server）、`shared/`
- `scoring.py` — 该项目的评分逻辑
- `test_cases/` — `NNN.json` 测试用例

## 基准测试场景

本 Benchmark 包含 8 个典型的智能体应用场景，按协作架构分为两类。

### A2A-H 架构（5 个）

采用"编排器 + 多专用 Agent 服务"的分布式架构，Agent 间通过 A2A 协议进行任务委托与结果汇总。每个场景中不同 Agent 使用不同框架实现（CrewAI、LangGraph、AutoGen），评测框架异构对系统性能的影响。

**BookWriter（书籍写作）**：Orchestrator → Outline Generator (AutoGen) → Chapter Writer (CrewAI) → Book Reviewer (LangGraph)

- **Outline Generator**：资深研究分析师 + 书籍架构师，先调研主题再生成完整章节大纲与叙事结构
- **Chapter Writer**：专业写手，单次写作会话内产出完整润色的章节（每章一次调用）
- **Book Reviewer**：审稿人，通读全书评估质量、一致性与连贯性

![BookWriter 架构图](./assets/bookwriter-architecture.png)

**LandingPageGenerator（落地页生成）**：Orchestrator → Idea Expansion (LangGraph) → Template Selection (AutoGen) → Content Creation (CrewAI)

- **Idea Expansion**：结合市场调研扩展并细化用户的原始创意
- **Template Selection**：根据创意分析结果挑选最合适的落地页模板
- **Content Creation**：基于模板生成完整的 HTML 落地页内容

![LandingPageGenerator 架构图](./assets/landingpage-architecture.png)

**RecruitmentAssistant（招聘助手）**：Orchestrator → Job Analysis (LangGraph) → Candidate Evaluation (CrewAI) → Interview Communication (AutoGen)

- **Job Analysis**：HR 分析师，解析岗位需求并输出结构化职位画像
- **Candidate Evaluation**：用结构化评估方法对候选人进行系统打分
- **Interview Communication**：生成面试问题、评估材料与沟通模板

![RecruitmentAssistant 架构图](./assets/recruitment-architecture.png)

**SocialMediaManager（社媒管理）**：Orchestrator → Topic Analyzer (LangGraph) → Content Generator (CrewAI) → Post Reviewer (AutoGen)

- **Topic Analyzer**：分析话题并产出社媒（X 平台）发帖洞察
- **Content Generator**：基于洞察生成帖子正文
- **Post Reviewer**：审稿人，把握帖子核心主旨并审核质量

![SocialMediaManager 架构图](./assets/socialmedia-architecture.png)

**SQLAssistant（SQL 助手）**：Orchestrator → SQL Generation (CrewAI) → Compliance Checker (LangGraph) → Result Interpreter (AutoGen)

- **SQL Generation**：将自然语言查询转换为已校验的 SQL
- **Compliance Checker**：数据治理官，确保 SQL 满足安全与合规标准
- **Result Interpreter**：业务分析师，把查询结果翻译成业务洞察与建议

![SQLAssistant 架构图](./assets/sqlassistant-architecture.png)

### MCP 架构（3 个）

采用单 Agent + MCP 工具的简洁架构，Agent 通过 MCP 协议调用外部工具完成特定任务。

**EmailResponder（邮件回复）**：单 Agent 通过 MCP 工具自动处理邮件——`fetch_new_emails` 拉取新邮件，过滤后生成回复草稿，`create_email_draft` 写回邮箱。

![EmailResponder 架构图](./assets/emailresponder-architecture.png)

**GameBuilder（游戏代码生成与校验）**：资深软件工程师 Agent 生成游戏代码，经 MCP 工具 `validate_python_code` 校验并修复，形成生成—校验—修复循环。

![GameBuilder 架构图](./assets/gamebuilder-architecture.png)

**MarkdownValidator（Markdown 文档质量校验）**：业务分析师 + QA 专家 Agent，通过 MCP 校验/lint 工具按固定规则检查 Markdown 文档质量。

![MarkdownValidator 架构图](./assets/markdownvalidator-architecture.png)

### 场景多样性

8 个场景覆盖不同的 Agent 数量（1~4）、框架组合（单一/混合）、通信模式（纯本地/全 HTTP）、任务复杂度层级：

- **简单校验型**（MarkdownValidator）：单 Agent + MCP，固定校验规则
- **内容生成型**（BookWriter、LandingPage、SocialMedia、GameBuilder）：多 Agent 协作的创意生成
- **流程决策型**（RecruitmentAssistant、EmailResponder）：多步骤的分析与决策
- **数据安全型**（SQLAssistant）：含合规校验的多阶段查询，双层重试机制

## 系统架构

### 双协议协同

本系统同时使用 MCP 和 A2A 两种业界前沿的智能体通信协议，是首个在 Benchmark 中同时覆盖两种协议的评测系统。

**MCP 协议**（Multi-agent-tool Co-invocation Protocol）负责共享工具的协同调用。实现上采用 JSONRPC 2.0 over HTTP/SSE，每个 MCP 工具包含结构化的 `name`、`description` 和 `inputSchema`，便于大模型理解与选择。MCP Server 独立部署、可跨项目复用。

**A2A 协议**（Agent-to-Agent）负责 Agent 间的状态同步、任务委托和协商。实现上采用 JSONRPC 2.0 over HTTP（`message/send` 方法），每个 A2A Server 通过 `AgentCard` 声明其能力和接口。Orchestrator 负责接收高层任务、分解为子任务、通过 A2A 协议委托给各专用 Agent、汇总结果。各 Agent 独立进程、独立端口，实现故障隔离。

**协议层成本**：双协议协同运行是评估 Agentic AI 系统综合性能的关键场景——MCP 的工具调用开销和 A2A 的服务间通信开销共同构成系统的协议层成本，需要被独立测量和比较。

### 评分体系

**两层评分**（见 `evaluation/`）：

- **轨迹分（T）**：基于 LCS 将 Agent 步骤序列与 ground truth 对比，适用于全部 8 个项目。
- **结果分（R）**：评估输出质量。SQL/LandingPage/MarkdownValidator 用规则评分，其余 5 个用 LLM 评判。

## 可观测性

Agentic AI 系统的分布式特性（多 Agent 服务 + MCP 工具 + A2A 通信）使得传统的单点日志无法满足全链路追踪需求。本系统采用 **Langfuse + OpenTelemetry 双层可观测性架构**。

![Langfuse + OpenTelemetry 双层可观测性架构图](./assets/observability-architecture.png)

- **Langfuse 层**（业务级追踪）：在每个工作流步骤创建 Span，记录 Agent 决策、LLM 调用（Token 消耗、模型、延迟）、工具调用参数与结果、业务元数据（任务 ID、重试次数、合规状态）。每个测试用例产生一条完整的 Trace，形成从根到叶的完整 Span 树。
- **OpenTelemetry 层**（传输级上下文传播）：通过 W3C `traceparent` Header 在 A2A HTTP 调用中传递追踪上下文，通过 `CrewAIInstrumentor` 和 `LiteLLMInstrumentor` 实现框架级自动插桩。通过 `x-langfuse-parent-observation-id` Header 维持 Langfuse 中的 Observation 父子层级。
- **跨服务追踪传播机制**：orchestrator 端通过 `inject(headers)` 注入 traceparent 和 obs-id，A2A Server 端通过 OpenTelemetry 中间件 `extract(carrier)` 提取并恢复上下文。K8s 部署时通过 `OTEL_RESOURCE_ATTRIBUTES` 注入 Pod IP、Node Name、Namespace 等维度标签。

### 全链路 Span 结构

每个测试用例产生一条完整的 Langfuse Trace，Span 层级覆盖所有通信边界：

- **根 Span**：`case_`（测试用例级别锚点）
- **工作流根 Span**：`_orchestrator`
- **编排层 Span**：`crew_execution` / `a2a_execution`（含重试标记和 metadata）
- **业务步骤 Span**：`generate_outline`、`write_chapters`、`check_compliance` 等
- **A2A 调用 Span（客户端）**：`a2a_call_`，含 server_name、URL、HTTP 状态等
- **服务端执行 Span**：`_server_execution`
- **框架自动 Span**：CrewAI Agent Task / LangGraph State Update / AutoGen Message、LLM Call（含 Token 统计）、Tool Call（含 MCP 开销）
- **Memory Span**：`memory_query` / `memory_save` / `memory_retrieval`

### 观测数据持久化

每条 Trace 的完整数据通过 `langfuse_trace.json` 保存到本地，支持离线分析和二次计算。K8s 环境中同时通过 OTLP 上报到 Langfuse Server，提供实时可视化。

### 运行 Trace 示例

以下为 8 个项目实际运行产生的 Langfuse Trace 截图，展示全链路 Span 层级、框架自动插桩与每次 LLM 调用的 token/成本统计。

**BookWriter** — `outline`(49.8s) → `chapter_writer_server_execution` → Crew kickoff → `Specialized Chapter Research Agent`(33.7s，调 `bocha_websearch_tool` + `extract_keywords`) → `Professional Chapter Content Writer`(25.1s，5145+2256 tokens)。展示 Chapter Writer 内部"先调研后写作"的双 Agent 模式。

![BookWriter Trace](./assets/bookwriter-trace.png)

**EmailResponder** — `email_auto_responder`(13.6s) → `crew_execution` → `Senior Email Analysis and Classification Specialist`(调 `fetch_new_emails`) → `create_email_draft` → `Expert Professional Email Response Composer`。展示 MCP 拉取邮件 → 分析 → 起草 → 润色的完整链路。

![EmailResponder Trace](./assets/emailresponder-trace.png)

**GameBuilder** — `game_builder_generation`(1m10s) → `Senior Software Engineer`(14.1s) → `Software Quality Control Engineer`(29.8s，调 `validate_python_code`) → `Chief Software Quality Control Engineer`(26.6s)。展示生成 → 校验 → 总工复核的闭环。

![GameBuilder Trace](./assets/gamebuilder-trace.png)

**LandingPageGenerator** — `expand_ideas`(14.1s，LangGraph agent + `langgraph_store_put/sqlite`) → `select_template`(1.9s，AutoGen `senior_react_engineer`) → `create_content`(26.3s，CrewAI `Landing Page Content Generator`)。展示 LangGraph → AutoGen → CrewAI 三框架混合的 Span 层级。

![LandingPage Trace](./assets/landingpage-trace.png)

**MarkdownValidator** — `markdown_validation`(8.7s，$0.05745) → `crew_execution` → `Requirements Manager`(调 `markdown_validation_tool`)。展示单 Agent + MCP 工具的简洁链路与成本归因。

![MarkdownValidator Trace](./assets/markdownvalidator-trace.png)

**RecruitmentAssistant** — `Recruitment`(45.7s) → `execute` → `job_analysis`(34.3s，LangGraph agent + `ChatOpenAI` + `unified_web_search` + `_should_continue` 路由)。展示 LangGraph 带条件路由与 web 搜索工具的 Agent 执行。

![Recruitment Trace](./assets/recruitment-trace.png)

**SocialMediaManager** — `SocialMedia`(32.1s) → `execute` → `topic_analysis`(22.1s，LangGraph agent + `keyword_extractor` + `topic_complexity_analyzer` + `_should_continue`)。展示 LangGraph 话题分析的自定义工具与路由。

![SocialMedia Trace](./assets/socialmedia-trace.png)

**SQLAssistant** — `test_case_001`(1m21s) → `generate_sql`(12.5s，Crew `Expert SQL Query Generator` + `get_database_schema`/`get_table_sample`/`get_column_stats` + `Senior SQL Code Reviewer`) → `check_compliance`(19.9s) → **business retry 1/2**(`generate_sql` / `check_compliance` 重试)。清晰展示双层重试机制在同一 Trace 内的记录。

![SQLAssistant Trace](./assets/sqlassistant-trace.png)

## 技术指标体系

本 Benchmark 建立多维技术指标体系，覆盖端到端效能、资源效率与成本、协议开销三个维度。

### 端到端效能

- **任务成功率**：成功完成任务数 / 总任务数，由各项目的 `scoring.py` 自动判定
- **端到端延迟**：从接收任务到输出结果的总耗时，从 Langfuse Trace 根 Span 的 duration 获取
- **重试率**：触发编排层或业务层重试的任务占比
- **合规通过率**：业务逻辑校验的通过率，以 SQLAssistant 的 `compliance_passed` 为代表

### 资源效率与成本

- **LLM Token 消耗**：单次任务的输入/输出 Token 量，由 LiteLLMInstrumentor 自动统计
- **LLM 调用成本**：Token 消耗 × 模型定价，Langfuse 自动归因计算

### 协议开销

- **MCP 工具调用开销**与 **A2A 服务间通信开销**：共同构成协议层成本，独立测量并对比，为架构选型提供量化依据。

## 评测矩阵

每个场景 × 多个测试用例 × 多维度配置的交叉评测：

- **模型变量**：Deepseek、GPT-4o-mini、GPT-4o、Claude Sonnet 等
- **重试策略**：0~3 次编排层重试 + 0~2 次业务层重试
- **并发度**：1、2、4 并发等
- **框架组合**：CrewAI-only、LangGraph-only、AutoGen-only、混合

## 评分实现

### 轨迹评分（T，全部 8 个项目）

`evaluation/trajectory.py` 基于 LCS 计算六项指标，加权合成轨迹分：

| 指标 | 权重 | 含义 |
|------|------|------|
| in_order | 0.30 | 顺序覆盖（LCS / GT 步骤数） |
| precision | 0.20 | TP / (TP + FP) |
| recall | 0.20 | TP / (TP + FN) |
| any_order | 0.10 | 忽略顺序的覆盖 |
| exact | 0.10 | 完全匹配 |
| single_tool | 0.10 | 关键工具使用 |

GT 步骤在 `configs/<app>.yaml` 中以 `type: AGENT/TOOL` + `name_pattern` 正则声明，并可指定 `focused_tools` 与 `parent_constraint`。

### 结果评分（R）

- **GT 规则评分**（`scoring/`，无需 LLM）：
  - **SQLAssistant**：100 分制 — SQL 质量 30 + 合规检查 30 + 执行成功 20 + 结果解释 20；执行失败零容忍，语法过但执行失败对 SQL 分扣 30%。
  - **LandingPageGenerator**：基于 `html_validation.json` 的综合规则评分。
  - **MarkdownValidator**：基于校验结果与 ground truth 的规则评分。
- **LLM judge**（`scoring/llm_judge.py`）：EmailResponder / RecruitmentAssistant / BookWriter / GameBuilder / SocialMediaManager，每模型抽样 30 条，由 LLM（gpt-4o / deepseek-chat）评分。

## 部署与运行

**每个项目的部署流程：**

1. `cp k8s/secret.example.yaml k8s/secret.yaml` — 填入 API key
2. `./build.sh` — 构建 Docker 镜像（base + 各服务）
3. `./deploy.sh` — apply namespace、configmap、secret、deployments、services
4. `./test.sh [case]` — 运行测试用例（默认 001），输出到 `~/bench-traces/<app>/`

```bash
cd <project>/

cp k8s/secret.example.yaml k8s/secret.yaml   # 编辑填入 API key
./build.sh && ./deploy.sh
./test.sh              # 默认用例 001
./test.sh 002          # 运行用例 002
# → 输出在 ~/bench-traces/<app>/
```

**评分：**

```bash
cd evaluation
sudo python3 scorer.py --output ./leaderboard.json

cd ../scoring
OPENAI_API_KEY="sk-xxx" \
python3 llm_judge.py --config ../evaluation/config.yaml --input-dir ~/RESULTS
```

配置文件：`evaluation/config.yaml`。完整评分流程见 `evaluation/README-zh.md`。

**环境要求：**

- Docker 24+、Kubernetes 1.28+、`kubectl`
- OPENAI API key（兼容 OpenAI 格式，如 DeepSeek）
- Langfuse 实例（用于 trace 收集）
- Python 3.11+

### K8s 部署拓扑

**A2A-H 项目**（以 BookWriter 为例）：1 namespace + 1 configmap + 1 secret + 1 orchestrator Job + 4 个 Deployment（mcp-server + outline-generator + chapter-writer + book-reviewer）+ 4 个 Service。各 Agent 服务独立端口、故障隔离。

**MCP 项目**（以 MarkdownValidator 为例）：1 namespace + 1 configmap + 1 secret + 1 Job + 1 个 Deployment（单 Agent + MCP 工具）。

所有 Deployment 通过 `OTEL_RESOURCE_ATTRIBUTES` 注入 Pod IP / Pod Name / Node Name / Namespace，支持按 K8s 维度筛选与聚合 Trace。

### 测试用例

每个项目在 `test_cases/` 下提供多个 `NNN.json` 用例（10+ 个），字段：

- `id` — 用例编号（如 `tc001`）
- `title` / `topic` — 任务标题与主题
- `goal` — 交给 orchestrator 的高层任务描述

`./test.sh [case]` 运行指定用例，输出落到 `~/bench-traces/<app>/`，含 `langfuse_trace.json` 完整 Trace。

## 测试验证

### 测试范围

本次测试覆盖全部 8 个基准测试项目，重点验证三项核心指标：

1. **架构完整性**：MCP 与 A2A 服务的启动、通信与协作是否正常。
2. **分布式追踪正确性**：每个 case 是否产生唯一的 Langfuse Trace，Span 层级是否正确，跨服务 Trace Context 是否正常传播。
3. **可观测性一致性**：8 个项目在 Langfuse 导入、自动插桩、K8s 元数据、环境变量等方面是否达到统一标准。

### 全量通过情况

全部 8 个项目通过基础设施测试，每个项目每个测试用例独立产生一条完整的 Langfuse Trace。关键验证数据如下：

- **MarkdownValidator**（MCP）：根 Span `markdown_validation`，含 `crew_execution` 重试 Span。CrewAI 自动插桩产生 Agent Task、LLM Call、Tool Call 三级 Span。
- **GameBuilder**（MCP）：MCP 服务正常启动，工具 `validate_python_code` 可用，SSE 通信正常。游戏代码生成、校验、修复循环 Span 完整。
- **EmailResponder**（MCP）：MCP 服务正常启动，工具 `fetch_new_emails`、`create_email_draft` 可用。邮件获取、过滤、回复生成的完整流程 Span。
- **BookWriter**（A2A-H）：MCP + Outline Generator + Chapter Writer + Book Reviewer 四个服务全量启动。`generate_outline`（AutoGen）→ `write_chapters`（CrewAI）→ `review_book`（LangGraph）三级工作流 Span 完整。
- **LandingPage**（A2A-H）：MCP + Idea Expansion + Template Selection + Content Creation 四个服务全量启动。Idea Expansion (LangGraph) → Template Selection (AutoGen) → Content Creation (CrewAI) 的多框架混合 Span 完整。
- **Recruitment**（A2A-H）：MCP + Job Analysis + Candidate Evaluation + Interview Communication 四个服务全量启动。Job Analysis (LangGraph) → Candidate Evaluation (CrewAI) → Interview Communication (AutoGen) 的完整工作流。
- **SocialMedia**（A2A-H）：MCP + Topic Analyzer + Content Generator + Post Reviewer 四个服务全量启动。Topic Analyzer (LangGraph) → Content Generator (CrewAI) → Post Reviewer (AutoGen) 的完整工作流。全程无错误。
- **SQLAssistant**（A2A-H）：MCP + SQL Generation + Compliance Checker + Result Interpreter 四个服务全量启动。`generate_sql` → `check_compliance` → `interpret_results` 三阶段 Span 完整，双层重试机制（编排层 + 业务层）在 Trace 中清晰记录。

### 分布式追踪验证

**全链路 Span 结构（以 BookWriter 为例）**：单条 Trace 的 Span 层级覆盖所有通信边界和 Agent 决策节点：

- `book_writing_orchestrator`（工作流根，含 session_id、topic、title）
- `generate_outline`（业务步骤）→ `a2a_call_outline_generator`（A2A 客户端）→ `outline_generator_autogen_execution`（服务端）→ AutoGen Agent Task + LLM Call
- `write_chapters`（业务步骤）→ `a2a_call_chapter_writer` × N（每章一次）→ `chapter_writer_server_execution` → CrewAI Agent Task + LLM Call
- `review_book`（业务步骤）→ `a2a_call_book_reviewer` → `book_reviewer_server_execution` → LangGraph State Update + LLM Call

每个 Span 包含完整的 metadata：A2A 调用 Span 记录 server_name、URL、payload_keys、http_status；服务端 Span 记录 agent 名称、框架类型；LLM Span 记录 Token 消耗。

SQLAssistant 在基础结构之上增加了双层重试追踪：编排层 `a2a_execution retry N` 和业务层 `generate_sql retry N`、`check_compliance retry N`，所有重试 Span 在同一 Trace 内清晰记录。

**跨服务 Trace Context 传播：**

- **W3C traceparent**：A2A-H 项目的 orchestrator 通过 `inject(headers)` 注入 traceparent Header，A2A Server 通过 OpenTelemetry 中间件 `extract(carrier)` 提取。在 SQLAssistant 运行日志中观察到 `Propagating trace context to sql_generation: 00---01` 的输出，验证 W3C 上下文正常传播。
- **x-langfuse-parent-observation-id**：4 个 A2A-H 项目的 orchestrator 通过 `langfuse.get_current_observation_id()` 获取当前 Observation ID 并注入 HTTP Header，A2A Server 中间件提取该 Header 设置为上游父 Observation，维持 Langfuse 中的 Observation 父子层级。
- **K8s 元数据注入**：通过 `OTEL_RESOURCE_ATTRIBUTES` 注入 Pod IP、Pod Name、Node Name、Namespace，支持按 K8s 维度的 Trace 筛选和聚合。

### 代码一致性

8 个项目在以下方面达到统一标准：

- **Langfuse 导入**：全部使用直接 SDK 导入
- **自动插桩**：全部启用 CrewAIInstrumentor + LiteLLMInstrumentor
- **K8s 部署配置**：全部包含完整的 OTEL_RESOURCE_ATTRIBUTES
- **crewai 版本兼容**：按各项目实际版本（0.130 ~ 0.203）区分记忆事件导入路径

### 结论

AINativeBench 成功构建了 8 个标准化的 AI Native 应用基准测试项目，覆盖 A2A-H 和 MCP 两种主流协作架构，以及 CrewAI、LangGraph、AutoGen 三种 Agent 框架的混合使用。全部项目在可观测性、容器化部署、测试入口方面达到统一标准。

核心验证结论：

- 每个项目每个测试用例独立产生一条完整的 Langfuse Trace，Span 层级覆盖从根节点到 LLM 调用的所有节点。
- MCP 与 A2A 双协议通信正常，跨服务 Trace Context 传播正确。
- 项目已具备投入正式评测使用的条件。

## 创新性

- **评测维度创新**：首次将物理性能（延迟、成本）与逻辑能力（成功率、合规率）统一到综合效能维度进行评测。
- **协议基准创新**：首个同时覆盖 MCP 和 A2A 双协议的 Benchmark，量化并对比两种协议的通信开销。
- **架构对比创新**：提供 A2A-H（分布式）与 MCP（集中式）两种架构的横向对比数据，为 Agentic AI 系统架构选型提供依据。
- **可观测性创新**：构建 Langfuse + OpenTelemetry 双层全链路追踪，覆盖从 HTTP 传输层到 Agent 决策层的每一个 Span。
- **多框架混合创新**：支持同一系统中 CrewAI、LangGraph、AutoGen 三种框架混合运行的性能评测。
