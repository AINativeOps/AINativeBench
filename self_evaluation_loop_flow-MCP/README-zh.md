# Shakespeare X Post 生成器（CrewAI + MCP）

基于 CrewAI 的系统，通过自动化迭代质量改进生成莎士比亚风格的 X（Twitter）帖子。系统分析主题，生成莎士比亚风格的内容，并通过自我评估循环验证输出。

## 项目概述

该项目实现了三阶段工作流程：
1. **主题分析**：提取关键洞察和创意角度
2. **内容生成**：创建莎士比亚风格的帖子（200-280 字符）
3. **质量审查**：根据风格、结构和语气要求进行验证

工作流程最多迭代 5 次（可配置），直到验证通过或达到最大尝试次数。

### 架构

系统使用**纯 CrewAI** 架构，采用直接 crew 调用。主要组件：
- **Orchestrator（编排器）**：协调工作流执行和重试逻辑
- **三个 CrewAI Crews**：专门用于分析、生成和审查的 AI 代理
- **MCP Server**：通过模型上下文协议（Model Context Protocol）提供验证和分析工具

### 项目结构

```
self_evaluation_loop_flow-MCP/
├── src/
│   ├── crews/                          # 三个专门的 CrewAI crews
│   │   ├── topic_analyzer/             # 主题分析
│   │   │   ├── topic_analyzer_crew.py  # 使用 keyword_extractor, topic_complexity_analyzer
│   │   │   └── config/
│   │   │       ├── agents.yaml         # Agent 定义
│   │   │       └── tasks.yaml          # 任务定义
│   │   ├── content_generator/          # 生成莎士比亚风格帖子
│   │   │   ├── shakespeare_generator_crew.py
│   │   │   └── config/
│   │   └── post_reviewer/              # 验证帖子
│   │       ├── post_review_crew.py     # 使用所有验证工具
│   │       └── config/
│   ├── orchestrator/
│   │   └── orchestrator.py             # 主要工作流协调器
│   ├── tools/
│   │   └── mcp_server.py               # 提供 7 个工具的 MCP 服务器
│   └── shared/
│       ├── types.py                    # Pydantic 数据模型
│       └── server_config.py            # 配置工具
├── test_cases/                         # 测试用例 JSON 文件（60 个用例）
├── test_results/                       # 生成的帖子和元数据
├── test.py                             # 自动化测试运行器
├── pyproject.toml                      # 依赖和脚本
└── .env                                # 配置（API keys、端口）
```

### 工作流程

1. **主题分析**：从主题中提取关键洞察和创意角度
2. **内容生成**：基于主题洞察创建莎士比亚风格的帖子
3. **质量评估**：验证字符数、结构、风格和语气
4. **迭代优化**：如果验证失败，根据反馈重新生成内容
5. **结果保存**：保存已验证的帖子或最佳尝试及元数据

## 安装

### 系统要求

- Python >=3.10 <3.14
- uv（推荐）或 pip

### 设置步骤

1. 安装依赖：
```bash
# 使用 uv（推荐）
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync

# 或使用 pip
pip install -e .
```

2. 配置环境：
```bash
cp .env.example .env
```

3. 在 `.env` 中添加你的 OpenAI API key：
```
OPENAI_API_KEY=your_api_key_here
```

## 使用方法

### 方法一：自动化测试（推荐）

**test.py** - 一键运行所有测试用例：

```bash
# 运行所有测试用例（无日志）
python test.py

# 使用详细日志运行（推荐）
python test.py --log
# 或
python test.py -l
```

**test.py 的功能：**
1. 清理之前运行遗留的 MCP 服务器进程
2. 自动启动 MCP 服务器（端口 8150+）
3. 对 `test_cases/` 目录中的每个测试用例执行 orchestrator
4. 显示每个用例的通过/失败状态测试摘要
5. 保存日志到 `logs/test_run_<timestamp>/`（使用 --log 参数时）
6. 退出时清理 MCP 服务器

**输出：**
- 测试结果在 `test_results/run_<timestamp>/`
- 日志在 `logs/test_run_<timestamp>/`（如果启用日志）
- 控制台摘要显示每个测试用例的成功/失败

### 方法二：手动执行

用于运行单个测试用例或调试：

#### 步骤 1：启动 MCP 服务器

**mcp_server.py** - 提供 7 个验证和分析工具：

```bash
# 使用自动检测端口启动（默认：8150+）
uv run mcp_server

# 指定自定义端口
uv run mcp_server --port 8200

# 禁用 .env 自动更新
uv run mcp_server --no-update-env
```

**MCP 服务器特性：**
- 从 8150 开始自动检测空闲端口
- 自动更新 `.env` 文件中的 `MCP_SERVER_URL`
- 提供 7 个工具：character_counter、emoji_detector、post_structure_validator、shakespearean_style_detector、tone_analyzer、keyword_extractor、topic_complexity_analyzer
- 服务器 URL：`http://127.0.0.1:<port>/sse`

#### 步骤 2：运行 Orchestrator

**orchestrator.py** - 执行完整的工作流程：

```bash
# 运行单个测试用例
uv run shakespeare_orchestrator test_cases/001.json

# 或使用不带路径/扩展名的文件名
uv run shakespeare_orchestrator 001
```

**Orchestrator 行为：**
- 从 `test_cases/<name>.json` 加载测试用例
- 执行三阶段工作流：分析 → 生成 → 审查
- 最多重试 5 次（通过 `MAX_RETRY_COUNT` 可配置）
- 将结果保存到 `test_results/run_<timestamp>/`
- 包含 Langfuse 追踪支持（可选）

### 测试用例

60 个测试用例位于 `test_cases/` 目录（001.json - 060.json）。

测试用例涵盖技术、社会、文化和哲学等各种主题。

### 创建自定义测试用例

在 `test_cases/` 目录中创建 JSON 文件：

```json
{
  "topic": "你的主题"
}
```

**字段：**
- `topic`（必需）：用于莎士比亚风格 X 帖子生成的主题

### 输出

结果保存到 `test_results/run_<timestamp>/`：

- `x_post.md`：成功验证的帖子
- `x_post_failed.md`：如果验证失败的最佳尝试
- `metadata.json`：运行元数据，包括重试次数、持续时间和状态
- `langfuse_trace.json`：追踪数据（如果配置了 Langfuse）

## 主要组件

### 1. MCP Server（mcp_server.py）

提供 7 个验证和分析工具：

**验证工具：**
- `character_counter_tool`：验证 200-280 字符范围
- `emoji_detector_tool`：检测并报告表情符号的存在
- `post_structure_validator`：验证 1-3-1 结构（1 个引子 + 3 个支撑 + 1 个总结）
- `shakespearean_style_detector`：分析古英语、短语和风格真实性
- `tone_analyzer`：检查讽刺和俏皮的语气

**分析工具：**
- `keyword_extractor`：从主题中提取关键概念
- `topic_complexity_analyzer`：分析主题复杂性并推荐方法

**配置：**
- 自动检测空闲端口（默认：8150+）
- 自动更新 `.env` 中的 `MCP_SERVER_URL`
- 基于 SSE 的通信

### 2. 三个 CrewAI Crews

#### Topic Analyzer Crew（主题分析 Crew）
- **Agent**：具有战略思维的主题分析师
- **工具**：keyword_extractor、topic_complexity_analyzer
- **输出**：主题洞察和创意角度

#### Content Generator Crew（内容生成 Crew）
- **Agent**：具有创意写作技能的莎士比亚专家
- **工具**：所有 7 个 MCP 工具用于自我验证
- **输出**：200-280 字符的莎士比亚风格 X 帖子
- **特性**：整合主题洞察和迭代反馈

#### Post Reviewer Crew（帖子审查 Crew）
- **Agent**：具有批判性分析技能的质量审查员
- **工具**：所有验证工具
- **输出**：带反馈的结构化验证结果
- **标准**：字符数、无表情符号、1-3-1 结构、莎士比亚风格、俏皮语气

### 3. Orchestrator（orchestrator.py）

协调完整的工作流程和重试逻辑：

**工作流步骤：**
1. `analyze_topic()`：调用 TopicAnalyzerCrew 提取洞察
2. `generate_content_with_feedback_loop()`：迭代生成和审查
   - 使用 ShakespeareGeneratorCrew 生成帖子
   - 使用 PostReviewCrew 验证
   - 如果验证失败，根据反馈重试
   - 继续直到有效或达到最大重试次数
3. `save_results()`：保存帖子、元数据和 Langfuse 追踪

**主要特性：**
- 直接 crew 调用（无 HTTP/RPC 开销）
- 业务逻辑重试循环（最多 5 次尝试）
- Crew 级别重试机制（最多 2 次尝试）
- Langfuse 追踪集成
- MCP 适配器管理

**配置：**
- `MAX_RETRY_COUNT`：业务逻辑重试（默认：5）
- `MAX_CREW_RETRIES`：Crew 级别重试（默认：2）
- `OPENAI_API_KEY`：必需
- `MCP_SERVER_URL`：由 MCP 服务器自动配置

### 4. Test Runner（test.py）

所有测试用例的自动化测试执行：

**特性：**
- 启动前清理：终止遗留的 MCP 进程
- 自动启动带端口检测的 MCP 服务器
- 对 `test_cases/` 中的所有用例顺序执行测试
- 带通过/失败状态的测试摘要
- 可选日志记录到 `logs/test_run_<timestamp>/`
- 优雅关闭和清理

**使用：**
```bash
python test.py          # 运行所有测试
python test.py --log    # 运行并记录日志
```

**输出：**
- 控制台：实时进度和摘要
- 日志：`logs/test_run_<timestamp>/mcp_server.log`、`orchestrator_<case>.log`
- 结果：每个测试用例的 `test_results/run_<timestamp>/`

## 高级用法

### 自定义服务端口

```bash
# 指定自定义端口
uv run mcp_server --port 8200
```

### 禁用自动 .env 更新

```bash
uv run mcp_server --no-update-env
```

### 自定义配置

修改 crew 配置：
- 编辑 `src/crews/*/config/agents.yaml` 以定义 agent
- 编辑 `src/crews/*/config/tasks.yaml` 以定义任务
- 修改 crew 文件（`*_crew.py`）以自定义逻辑和工具使用

## 开发

### 项目脚本

在 `pyproject.toml` 中定义：
- `mcp_server`：启动 MCP 服务器
- `shakespeare_orchestrator`：运行 orchestrator

### 依赖

主要依赖：
- `crewai[tools]`：多代理编排框架
- `crewai-tools[mcp]`：crewAI 的 MCP 集成
- `mcp`：模型上下文协议实现
- `uvicorn`：ASGI 服务器
- `httpx`：异步通信的 HTTP 客户端
- `python-dotenv`：环境变量管理
- `pydantic`：数据验证
- `langfuse`：LLM 追踪（可选）

## 主要特性

### 自我评估循环
- 带反馈整合的迭代生成
- 最多 5 次重试尝试（可配置）
- 根据多个质量标准验证
- 如果验证失败，保存最佳尝试

### 质量验证
- 字符数：200-280 字符
- 不允许表情符号
- 1-3-1 结构：1 个引子 + 3 个支撑 + 1 个总结
- 莎士比亚语言真实性
- 讽刺和俏皮的语气

### 可观测性
- Langfuse 追踪（可选）
- 详细日志记录
- 元数据追踪（尝试次数、持续时间、状态）
- 追踪导出为 JSON

## 故障排除

### 常见问题

**端口已被占用**：
- 服务自动检测空闲端口。如果问题持续，使用 `--port` 指定自定义端口

**找不到服务 URL**：
- 确保在启动 orchestrator 之前所有服务都在运行
- 检查 `.env` 文件中的正确服务 URL

**Orchestrator 立即失败**：
- 验证 `.env` 中设置了 `OPENAI_API_KEY`
- 确保 MCP 服务器正在运行

**服务启动失败**：
- 如果使用 `--log` 运行，检查 `logs/` 目录中的日志
- 验证 Python 版本是 3.10-3.13
- 确保所有依赖已安装：`uv sync`

## 高级配置

### 环境变量

`.env` 中的关键设置：

```bash
# 必需
OPENAI_API_KEY=your_api_key

# 模型配置
MODEL_NAME=gpt-4o-mini         # 默认模型
TEMPERATURE=0.1                 # 生成温度（0.0-1.0）
TOP_P=0.3                       # Top-p 采样

# 重试配置
MAX_RETRY_COUNT=5               # 业务逻辑重试
MAX_CREW_RETRIES=2              # Crew 级别重试

# MCP 服务器（自动配置）
MCP_SERVER_URL=http://127.0.0.1:8150/sse

# 可选：Langfuse 追踪
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_HOST=http://localhost:3001
```

### Langfuse 集成

可选的 LLM 追踪和可观测性：

1. 设置 Langfuse（本地或云端）
2. 在 `.env` 中配置环境变量
3. 追踪自动保存到 `test_results/run_*/langfuse_trace.json`
4. 在 `{LANGFUSE_HOST}/trace/{trace_id}` 查看追踪

## 支持

有关 crewAI 和 MCP 的更多信息：
- [CrewAI 文档](https://docs.crewai.com)
- [MCP 文档](https://modelcontextprotocol.io)
- [CrewAI GitHub](https://github.com/joaomdmoura/crewai)
- [CrewAI Discord](https://discord.com/invite/X4JWnZnxPb)

## 许可证

该项目是 crewAI 示例集合的一部分。

---

**快速开始总结**：
```bash
# 1. 安装依赖
uv sync

# 2. 配置环境
cp .env.example .env
# 编辑 .env 并添加你的 OPENAI_API_KEY

# 3. 运行自动化测试
python test.py --log

# 4. 查看结果
cat test_results/run_*/x_post.md
cat logs/test_run_*/orchestrator_*.log
```
