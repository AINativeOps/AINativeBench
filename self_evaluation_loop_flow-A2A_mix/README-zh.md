# Shakespeare X Post 生成器（A2A 架构）

基于 CrewAI 的多智能体系统，通过自我评估生成莎士比亚风格的 X 帖子（200-280 字符），并进行迭代质量改进。采用 A2A（智能体对智能体）架构实现分布式服务通信。

## 项目概述

本项目展示了生产就绪的 A2A 架构，三个独立的 AI 服务协作生成、评估和改进莎士比亚风格的社交媒体帖子。系统根据反馈迭代，直到通过验证或达到重试限制。

### 核心架构

**A2A（智能体对智能体）协议与 HTTP/JSONRPC** 提供：
- **服务独立性**：每个服务作为独立进程运行
- **横向可扩展性**：根据负载独立扩展各个服务
- **故障隔离**：单个服务故障不会导致整个系统崩溃
- **可观测性**：完整的 OpenTelemetry 和 Langfuse 追踪支持

### 项目结构

```
self_evaluation_loop_flow-A2A_mix/
├── src/
│   ├── a2a_servers/                # 独立的 A2A 服务（HTTP/JSONRPC）
│   │   ├── topic_analyzer/         # 服务 1：主题分析
│   │   │   ├── __main__.py        # 服务入口点
│   │   │   ├── agent.py           # A2A 智能体包装器
│   │   │   ├── agent_executor.py  # A2A 协议实现
│   │   │   ├── topic_analyzer_crew.py  # CrewAI crew 逻辑
│   │   │   └── config/            # 智能体和任务配置
│   │   │       ├── agents.yaml
│   │   │       └── tasks.yaml
│   │   ├── content_generator/      # 服务 2：内容生成
│   │   │   └── （类似结构）
│   │   └── post_reviewer/          # 服务 3：质量验证
│   │       └── （类似结构）
│   ├── orchestrator/
│   │   └── orchestrator.py         # 工作流协调器（调用 A2A 服务）
│   ├── tools/
│   │   └── mcp_server.py           # MCP 服务器（提供 7 个验证工具）
│   └── shared/
│       ├── types.py                # 共享数据模型
│       └── server_config.py        # 服务器配置工具
├── test_cases/                     # JSON 测试用例文件
├── test_results/                   # 生成的帖子和元数据
├── logs/                           # 服务和编排器日志
├── test.py                         # 自动化测试运行器
├── pyproject.toml                  # 依赖和脚本
└── .env                            # 环境配置
```

### 工作流程

1. **主题分析**：从主题中提取关键见解和创意角度
2. **内容生成**：基于主题见解创建莎士比亚风格的帖子
3. **质量评估**：验证字符数、结构、风格和语气
4. **迭代改进**：如果验证失败，根据反馈重新生成内容
5. **结果保存**：保存已验证的帖子或最佳尝试结果及元数据

## 安装

### 环境要求

- Python >=3.10 <3.14
- uv（推荐）或 pip

### 安装步骤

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

3. 在 `.env` 中添加 OpenAI API 密钥：
```
OPENAI_API_KEY=your_api_key_here
MODEL_NAME=openai/gpt-4o-mini  # 推荐：支持标准函数调用
```

### 模型兼容性

Post Reviewer（AutoGen）支持所有模型。非标准函数调用格式（如 GPT-5）会自动修复。

**推荐**：`gpt-4o-mini`（标准格式、更快、更便宜）

## 使用方法

### 快速开始：test.py（推荐）

运行整个系统的最简单方式：

```bash
# 运行所有测试用例，不输出详细日志
python test.py

# 运行并输出详细日志（推荐用于调试）
python test.py --log
```

**test.py 的功能：**

1. **启动前清理**：终止占用所需端口的遗留进程
2. **服务启动**：按顺序自动启动 4 个服务：
   - MCP Server（端口 8150+）
   - Topic Analyzer（端口 10001）
   - Content Generator（端口 10002）
   - Post Reviewer（端口 10003）
3. **测试执行**：对 `test_cases/` 中的每个 `.json` 文件运行编排器
4. **结果摘要**：显示所有测试用例的通过/失败统计
5. **清理**：退出时优雅地关闭所有服务
6. **日志记录**：（如果使用 `--log`）将所有日志保存到 `logs/test_run_<timestamp>/`

**输出：**
- 测试结果：`test_results/run_<timestamp>/`
- 服务日志：`logs/test_run_<timestamp>/`（使用 `--log` 标志）

**使用场景：**
- **开发**：快速端到端测试
- **CI/CD**：自动化测试流水线
- **演示**：展示系统端到端工作

### 手动模式：单独运行服务

用于开发或调试单个组件：

#### 步骤 1：启动 MCP Server

```bash
# 终端 1：MCP Server
uv run mcp_server
# 等待："📡 Server URL: http://127.0.0.1:8150/sse"
```

#### 步骤 2：启动 A2A 服务

```bash
# 终端 2：Topic Analyzer
uv run topic_analyzer_server
# 等待："Topic Analyzer A2A server started at http://127.0.0.1:10001"

# 终端 3：Content Generator
uv run content_generator_server
# 等待："Content Generator A2A server started at http://127.0.0.1:10002"

# 终端 4：Post Reviewer
uv run post_reviewer_server
# 等待："Post Reviewer A2A server started at http://127.0.0.1:10003"
```

#### 步骤 3：运行编排器

```bash
# 终端 5：运行单个测试用例
uv run shakespeare_orchestrator test_cases/case_flying_cars.json

# 或使用短名称（自动添加 .json 和 test_cases/ 前缀）
uv run shakespeare_orchestrator case_flying_cars
```

**何时使用手动模式：**
- 调试特定服务
- 测试配置更改
- 开发新功能
- 实时检查服务日志

### 可用测试用例

测试用例位于 `test_cases/` 目录：

- `case_flying_cars.json` - 未来的飞行汽车
- `case_ai_ethics.json` - AI 伦理和道德
- `case_climate_change.json` - 气候变化和技术
- `case_crypto.json` - 加密货币和区块链
- `case_social_media.json` - 社交媒体影响

### 创建自定义测试用例

在 `test_cases/` 中创建 JSON 文件：

```json
{
  "topic": "你的主题",
  "description": "可选描述"
}
```

### 输出

结果保存到 `test_results/run_<timestamp>/`：

- `x_post.md`：成功验证的帖子
- `x_post_failed.md`：验证失败时的最佳尝试
- `metadata.json`：运行元数据，包括重试次数、持续时间和状态
- `langfuse_trace.json`：追踪数据（如果配置了 Langfuse）

## 主要组件

### A2A 服务

#### Topic Analyzer（端口 10001）
- 分析主题并提取关键见解
- 提供创意角度和复杂度评估
- 使用 MCP 工具：`keyword_extractor`、`topic_complexity_analyzer`

#### Content Generator（端口 10002）
- 生成莎士比亚风格的 X 帖子（200-280 字符）
- 融合主题见解和迭代反馈
- 创建机智、讽刺、俏皮且语言真实的帖子
- 使用所有 MCP 验证工具进行自我检查

#### Post Reviewer（端口 10003）
- 根据严格的质量标准验证帖子：
  - 字符数：200-280
  - 无表情符号
  - 1-3-1 结构格式
  - 莎士比亚风格真实性
  - 讽刺和俏皮的语气
- 返回带有反馈的结构化验证结果

### A2A 服务架构

每个 A2A 服务遵循相同的结构：

**通用组件：**
- `__main__.py`：服务入口点，启动 HTTP/JSONRPC 服务器
- `agent.py`：A2A 智能体包装器（A2AAgent 类）
- `agent_executor.py`：A2A 协议执行器（处理传入请求）
- `*_crew.py`：CrewAI crew 定义（业务逻辑）
- `config/agents.yaml`：智能体角色、目标、背景故事
- `config/tasks.yaml`：任务描述和预期输出

**服务特定功能：**

**Topic Analyzer（端口 10001）**
- 使用 MCP 工具：`keyword_extractor`、`topic_complexity_analyzer`
- 返回结构化的主题见解
- 输入：`{"topic": "..."}`
- 输出：`{"insights": "..."}`

**Content Generator（端口 10002）**
- 使用所有 5 个 MCP 验证工具
- 融合主题见解和反馈
- 输入：`{"topic": "...", "topic_insights": "...", "feedback": "..."}`
- 输出：`{"x_post": "..."}`

**Post Reviewer（端口 10003）**
- 基于 AutoGen 的验证
- 返回结构化验证结果
- 输入：`{"x_post": "..."}`
- 输出：`{"valid": true/false, "feedback": "..."}`

**使用自定义选项启动服务：**
```bash
# 自定义端口
uv run topic_analyzer_server --port 20001

# 阻止 .env 更新
uv run content_generator_server --no-update-env

# 两个选项都使用
uv run post_reviewer_server --port 20003 --no-update-env
```

### 组件详细说明

#### 1. test.py - 自动化测试运行器

**目的**：一键测试和演示

**核心函数：**
- `cleanup_existing_processes()`：终止占用所需端口的进程
- `start_service(key)`：启动单个服务并进行健康检查
- `run_test_case(case_file)`：为测试用例执行编排器
- `main()`：编排完整的测试工作流

**用法：**
```bash
python test.py           # 运行所有测试，最少输出
python test.py --log     # 运行并输出详细日志
python test.py -l        # --log 的简写形式
```

**行为：**
- MCP server 启动后等待 6 秒（健康检查）
- 每个 A2A 服务启动后等待 8 秒
- 测试用例之间暂停 2 秒
- 退出码：0（全部通过）或 1（任何失败）

#### 2. mcp_server.py - Model Context Protocol 服务器

**目的**：通过 MCP 协议提供验证和分析工具

**工具类别：**

**内容验证**（由 Content Generator 和 Post Reviewer 使用）：
- `character_counter_tool`：验证 200-280 字符范围
- `emoji_detector_tool`：检测并标记表情符号
- `post_structure_validator`：验证 1-3-1 结构（4-6 行）
- `shakespearean_style_detector`：检查古体代词、短语
- `tone_analyzer`：验证讽刺和俏皮的语气

**主题分析**（由 Topic Analyzer 使用）：
- `keyword_extractor`：从主题中提取关键概念
- `topic_complexity_analyzer`：评估主题复杂度

**核心函数：**
- `find_free_port()`：自动检测可用端口（从 8150 开始）
- `update_env_file()`：更新 `.env` 中的 `MCP_SERVER_URL`
- `main()`：启动 FastMCP 服务器和 SSE 端点

**用法：**
```bash
# 自动检测端口并启动
uv run mcp_server

# 指定自定义端口
uv run mcp_server --port 8200

# 启动时不更新 .env
uv run mcp_server --no-update-env
```

**输出：**
```
🔍 Auto-detected free port: 8150
✅ Updated .env: MCP_SERVER_URL=http://127.0.0.1:8150/sse
🚀 Starting MCP Server for Self-Evaluation Loop Tools
📡 Server URL: http://127.0.0.1:8150/sse
🔧 Tools available: 7 tools
```

#### 3. orchestrator.py - 工作流协调器

**目的**：协调三个 A2A 服务执行完整的工作流

**核心类：`ShakespeareOrchestrator`**

**核心方法：**
- `call_a2a_agent(url, payload, agent_name)`：HTTP/JSONRPC 通信
- `analyze_topic()`：调用 Topic Analyzer 服务
- `generate_content_with_feedback_loop()`：在循环中调用 Content Generator + Post Reviewer
- `save_results(output_dir)`：保存 X 帖子、元数据和追踪数据
- `run(topic, output_dir)`：主工作流入口点

**工作流执行：**
```
1. 从 JSON 文件加载测试用例
2. 调用 Topic Analyzer → 获取见解
3. 循环（最多 5 次尝试）：
   a. 调用 Content Generator → 获取 X 帖子
   b. 调用 Post Reviewer → 获取验证结果
   c. 如果有效：跳出循环
   d. 如果无效：使用反馈进行下一次尝试
4. 将结果保存到 test_results/
5. （可选）检索 Langfuse 追踪数据
```

**重试机制：**
- **内部循环**：最多 5 次内容生成尝试
- **Crew 级别重试**：如果整个工作流失败，最多重试 2 次
- 两者都可通过环境变量配置

**环境变量：**
- `OPENAI_API_KEY`：必需
- `MAX_RETRY_COUNT`：内部循环重试次数（默认：5）
- `MAX_CREW_RETRIES`：Crew 级别重试次数（默认：2）
- 服务 URL（由 A2A 服务器自动设置）

**用法：**
```bash
# 运行单个测试用例
uv run shakespeare_orchestrator test_cases/case_flying_cars.json

# 或使用短名称
uv run shakespeare_orchestrator case_flying_cars
```

**输出结构：**
```
test_results/run_<timestamp>/
├── x_post.md              # 已验证的帖子（如果成功）
├── x_post_failed.md       # 最佳尝试（如果失败）
├── metadata.json          # 运行统计和元数据
└── langfuse_trace.json    # 追踪数据（如果启用 Langfuse）
```

### 服务配置

每个 A2A 服务都有自己的配置文件：

**agents.yaml**：定义智能体角色、目标和背景故事
**tasks.yaml**：定义任务描述和预期输出

## 高级用法

### 自定义服务端口

```bash
# 指定自定义端口
uv run topic_analyzer_server --port 20001
uv run content_generator_server --port 20002
uv run post_reviewer_server --port 20003
```

### 禁用自动 .env 更新

```bash
uv run topic_analyzer_server --no-update-env
```

### 自定义配置

修改服务配置：
- 编辑 `src/a2a_servers/*/config/agents.yaml` 修改智能体定义
- 编辑 `src/a2a_servers/*/config/tasks.yaml` 修改任务定义
- 修改 crew 文件（`*_crew.py`）自定义逻辑和工具使用

## 开发

### 项目脚本

在 `pyproject.toml` 中定义：
- `mcp_server`：启动 MCP 服务器
- `topic_analyzer_server`：启动 Topic Analyzer 服务
- `content_generator_server`：启动 Content Generator 服务
- `post_reviewer_server`：启动 Post Reviewer 服务
- `shakespeare_orchestrator`：运行编排器

### 依赖

主要依赖：
- `crewai[tools]`：多智能体编排框架
- `crewai-tools[mcp]`：CrewAI 的 MCP 集成
- `mcp`：Model Context Protocol 实现
- `uvicorn`：用于 A2A 服务的 ASGI 服务器
- `a2a-sdk`：A2A 协议实现
- `httpx`：异步通信的 HTTP 客户端
- `python-dotenv`：环境变量管理
- `pydantic`：数据验证
- `langfuse`：LLM 追踪（可选）

## 架构优势

### 对比 Flow 架构

| 特性 | Flow | A2A |
|---------|------|-----|
| **部署** | 单进程 | 多进程（独立服务）|
| **通信** | 直接函数调用 | HTTP/JSONRPC |
| **可扩展性** | 仅垂直扩展 | 水平扩展（独立扩展各个服务）|
| **故障隔离** | 单点故障 | 服务级别隔离 |
| **可观测性** | 基本日志 | 完整追踪上下文（OpenTelemetry + Langfuse）|
| **团队协作** | 单体架构 | 服务的并行开发 |

### 何时使用 A2A

✅ **推荐用于**：
- 生产部署
- 高可用性要求
- 多团队开发
- 需要独立扩展特定服务
- 需要详细的可观测性

## 故障排除

### 常见问题

**端口已被占用**：
- 服务会自动检测空闲端口。如果问题仍然存在，使用 `--port` 指定自定义端口

**找不到服务 URL**：
- 确保在启动编排器之前所有服务都在运行
- 检查 `.env` 文件中的服务 URL 是否正确

**编排器立即失败**：
- 验证 `.env` 中是否设置了 `OPENAI_API_KEY`
- 检查所有 A2A 服务是否可在配置的 URL 访问
- 确保 MCP 服务器正在运行

**服务启动失败**：
- 如果使用 `--log` 运行，检查 `logs/` 目录中的日志
- 验证 Python 版本是否为 3.10-3.13
- 确保已安装所有依赖：`uv sync`

## 可观测性

### Langfuse 集成（可选）

要启用 Langfuse 的 LLM 追踪：

1. 设置 Langfuse（本地或云端）
2. 在 `.env` 中添加：
```
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_HOST=http://localhost:3001
```

3. 追踪数据将自动保存到 `test_results/run_*/langfuse_trace.json`

## 从 Flow 架构迁移

本项目是从原始的基于 Flow 的架构迁移而来。主要变化：

1. **三个独立的 A2A 服务**而不是嵌入式 crews
2. **HTTP/JSONRPC 通信**而不是直接函数调用
3. **编排器**而不是 Flow 装饰器
4. **服务级别的故障隔离**和独立扩展
5. **增强的可观测性**，支持 OpenTelemetry 和 Langfuse

有关详细的迁移文档，请参阅父目录中的迁移策略文档。

## 支持

有关 crewAI 和 A2A 的更多信息：
- [CrewAI 文档](https://docs.crewai.com)
- [Google A2A 协议](https://github.com/google/a2a)
- [MCP 文档](https://modelcontextprotocol.io)
- [CrewAI GitHub](https://github.com/joaomdmoura/crewai)
- [CrewAI Discord](https://discord.com/invite/X4JWnZnxPb)

## 许可证

本项目是 crewAI 示例集合的一部分。

---

**快速开始摘要**：
```bash
# 1. 安装
uv sync

# 2. 配置
cp .env.example .env
# 在 .env 中添加你的 OPENAI_API_KEY

# 3. 运行所有测试（推荐）
python test.py --log

# 4. 查看结果
cat test_results/run_*/x_post.md
cat logs/test_run_*/orchestrator_*.log
```
