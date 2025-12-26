# Shakespeare X Post Generator (A2A 架构)

[English](./README.md) | [中文](./README-zh.md)

基于 CrewAI 的项目，使用 A2A (Agent-to-Agent) 架构实现自动化莎士比亚风格 X 帖子生成与自我评估工作流。

## 项目概述

本项目展示了一个多智能体工作流，其中三个独立的 AI 服务协作生成、评估并迭代改进莎士比亚风格的社交媒体帖子。系统使用基于 HTTP/JSONRPC 的 A2A 协议进行服务间通信。

### 架构设计

项目实现了 **A2A (Agent-to-Agent) 协议**，包含以下组件：

- **MCP Server**: 通过模型上下文协议（Model Context Protocol）提供验证和分析工具
- **Topic Analyzer Service**: 分析输入主题并提取关键见解
- **Content Generator Service**: 基于主题见解创建莎士比亚风格的帖子
- **Post Reviewer Service**: 根据质量标准验证帖子
- **Orchestrator**: 协调工作流并管理自我评估循环

## 项目结构

```
shakespeare-x-post-a2a/
├── src/
│   ├── a2a_servers/              # 独立的 A2A 服务
│   │   ├── topic_analyzer/       # 主题分析服务（端口 10001）
│   │   │   ├── __main__.py      # 服务入口
│   │   │   ├── agent.py         # A2A 智能体包装器
│   │   │   ├── agent_executor.py # A2A 协议处理器
│   │   │   └── topic_analyzer_crew.py # CrewAI crew 定义
│   │   ├── content_generator/    # 内容生成服务（端口 10002）
│   │   └── post_reviewer/        # 帖子审核服务（端口 10003）
│   ├── orchestrator/
│   │   └── orchestrator.py      # 工作流编排逻辑
│   ├── tools/
│   │   └── mcp_server.py        # MCP 工具服务器（端口 8150+）
│   └── shared/
│       ├── types.py             # 数据模型
│       └── server_config.py     # 配置工具
├── test_cases/                   # 测试用例 JSON 文件
├── test_results/                 # 输出目录
├── test.py                       # 自动化测试运行器
├── pyproject.toml               # 项目依赖和脚本
└── .env                         # 环境配置
```

## 工作流程

1. **主题分析**: Topic Analyzer 服务提取关键见解和创意角度
2. **内容生成**: Content Generator 创建莎士比亚风格的帖子（200-280 字符）
3. **质量审核**: Post Reviewer 验证结构、风格和语气
4. **迭代优化**: 循环继续，根据反馈改进，直到验证通过或达到最大重试次数
5. **输出结果**: 保存验证通过的帖子（或最佳尝试）及元数据

## 安装

### 系统要求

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

2. 配置环境变量：
```bash
cp .env.example .env
```

3. 在 `.env` 中添加您的 OpenAI API 密钥：
```
OPENAI_API_KEY=your_api_key_here
```

## 使用方法

### 使用 test.py 快速启动（推荐）

`test.py` 脚本提供所有测试用例的自动化执行：

```bash
# 运行所有测试用例
python test.py

# 启用详细日志
python test.py --log
```

**test.py 功能说明：**
- 终止配置端口上的现有服务进程
- 启动所有必需的服务（MCP 服务器 + 3 个 A2A 服务）
- 执行 `test_cases/` 目录中的所有测试用例
- 生成包含通过/失败状态的测试摘要
- 完成后停止所有服务
- 将日志保存到 `logs/test_run_<timestamp>/`（使用 `--log` 时）

**配置说明：**
- 端口设置从 `.env` 文件读取
- 服务启动等待时间：MCP 6秒，A2A 服务 8秒
- 启用日志时输出每个测试用例的编排器日志

### 手动管理服务

用于开发或调试时手动管理服务：

#### 1. 启动 MCP Server (mcp_server.py)

MCP 服务器提供验证和分析工具：

```bash
uv run mcp_server
# 从 8150 开始自动检测可用端口
# 自动更新 .env 中的 MCP_SERVER_URL
```

**可用选项：**
```bash
uv run mcp_server --port 9000        # 使用指定端口
uv run mcp_server --no-update-env    # 不更新 .env 文件
```

**提供的工具：**
- `character_counter_tool`: 验证字符数（200-280）
- `emoji_detector_tool`: 检测表情符号
- `post_structure_validator`: 验证 1-3-1 结构
- `shakespearean_style_detector`: 分析莎士比亚语言特征
- `tone_analyzer`: 检查讽刺/俏皮的语气
- `keyword_extractor`: 提取主题关键词
- `topic_complexity_analyzer`: 分析主题复杂度

#### 2. 启动 A2A 服务

每个服务独立运行：

```bash
# 在不同的终端中：
uv run topic_analyzer_server        # 端口 10001
uv run content_generator_server     # 端口 10002
uv run post_reviewer_server         # 端口 10003
```

服务在启动时自动更新 `.env` 中的 URL。

#### 3. 运行编排器

编排器协调整个工作流：

```bash
# 使用测试用例文件运行
uv run shakespeare_orchestrator test_cases/case_flying_cars.json

# 或只使用用例名称
uv run shakespeare_orchestrator case_flying_cars
```

**编排器行为：**
- 从 `.env` 读取服务 URL
- 执行流程：主题分析 → 内容生成循环 → 审核 → 保存
- 默认最大重试次数：5（通过 `.env` 中的 `MAX_RETRY_COUNT` 设置）
- 保存结果到 `test_results/run_<timestamp>/`

### 测试用例

测试用例文件是 `test_cases/` 目录中的 JSON 文件：

```json
{
  "topic": "您的主题",
  "description": "可选描述"
}
```

现有测试用例涵盖多个主题（飞行汽车、AI 伦理、气候变化等）。

### 输出结构

结果保存到 `test_results/run_<timestamp>/`：

- `x_post.md` 或 `x_post_failed.md`: 生成的帖子及主题分析
- `metadata.json`: 执行元数据（重试次数、持续时间、验证状态）
- `langfuse_trace.json`: 追踪数据（如果配置了 Langfuse）

## 核心组件

### 1. test.py - 自动化测试运行器

**用途**: 提供一键执行整个系统。

**核心函数：**
- `cleanup_existing_processes()`: 终止所需端口上的进程
- `start_service(key)`: 启动单个服务并记录日志
- `run_test_case(case_file)`: 为测试用例执行编排器
- `main()`: 编排完整的测试工作流

**使用示例：**
```bash
python test.py              # 运行所有测试，无日志
python test.py --log        # 运行并启用详细日志
```

### 2. mcp_server.py - MCP 工具服务器

**用途**: 通过模型上下文协议提供验证和分析工具。

**实现细节：**
- 基于 FastMCP 框架构建
- 将 7 个工具作为异步函数暴露，使用 `@mcp.tool()` 装饰器
- 从 8150 开始自动检测可用端口
- 启动时更新 `.env` 中的 `MCP_SERVER_URL`

**工具分类：**
- **验证类**: 字符计数器、表情检测器、结构验证器
- **风格分析**: 莎士比亚风格检测器、语气分析器
- **主题分析**: 关键词提取器、复杂度分析器

**启动方式：**
```bash
uv run mcp_server           # 自动端口检测
uv run mcp_server --port 9000 --no-update-env  # 自定义选项
```

### 3. orchestrator.py - 工作流协调器

**用途**: 协调多服务工作流与自我评估循环。

**核心类和方法：**
```python
class ShakespeareOrchestrator:
    async def call_a2a_agent()      # HTTP/JSONRPC 通信
    async def analyze_topic()        # 步骤 1: 主题分析
    async def generate_content_with_feedback_loop()  # 步骤 2-4
    def save_results()               # 步骤 5: 输出保存
    async def run()                  # 主入口点
```

**配置（通过 .env）：**
- `TOPIC_ANALYZER_URL`, `CONTENT_GENERATOR_URL`, `POST_REVIEWER_URL`
- `MAX_RETRY_COUNT`: 内部循环最大重试次数（默认：5）
- `MAX_CREW_RETRIES`: Crew 层级重试次数（默认：2）
- `OPENAI_API_KEY`: 必需

**执行方式：**
```bash
uv run shakespeare_orchestrator test_cases/case_name.json
```

### 4. A2A 服务 (topic_analyzer, content_generator, post_reviewer)

**通用结构：**
```
service_name/
├── __main__.py              # FastAPI 服务器设置
├── agent.py                 # A2A 智能体包装器
├── agent_executor.py        # 使用 A2A 协议执行 CrewAI crew
├── {service}_crew.py        # CrewAI crew 定义
└── config/
    ├── agents.yaml          # 智能体定义
    └── tasks.yaml           # 任务定义
```

**服务职责：**
- **Topic Analyzer**: 使用 `keyword_extractor` 和 `topic_complexity_analyzer` 工具
- **Content Generator**: 使用所有验证工具进行自我检查
- **Post Reviewer**: 根据标准验证（200-280 字符、无表情、1-3-1 结构、莎士比亚风格）

**启动方式：**
```bash
uv run topic_analyzer_server        # 端口 10001
uv run content_generator_server     # 端口 10002
uv run post_reviewer_server         # 端口 10003
```

除非指定 `--no-update-env`，否则每个服务在启动时会自动更新 `.env` 中的 URL。

## 配置

### 服务端口

默认端口（可通过 `--port` 标志配置）：
- MCP Server: 8150+（自动检测）
- Topic Analyzer: 10001
- Content Generator: 10002
- Post Reviewer: 10003

### 智能体配置

每个服务都有 YAML 配置文件：
- `agents.yaml`: 定义智能体角色、目标、背景故事
- `tasks.yaml`: 定义任务、描述、预期输出

修改这些文件和 `*_crew.py` 来自定义行为。

### 环境变量

`.env` 中的必需配置：
```bash
OPENAI_API_KEY=your_key_here
```

服务自动管理的配置：
```bash
MCP_SERVER_URL=http://127.0.0.1:8150/sse
TOPIC_ANALYZER_URL=http://localhost:10001
CONTENT_GENERATOR_URL=http://localhost:10002
POST_REVIEWER_URL=http://localhost:10003
```

可选配置：
```bash
MAX_RETRY_COUNT=5          # 编排器内部循环重试次数
MAX_CREW_RETRIES=2         # Crew 层级重试次数
LANGFUSE_SECRET_KEY=...    # 用于追踪
LANGFUSE_PUBLIC_KEY=...
LANGFUSE_HOST=http://localhost:3000
```

## 开发

### 项目命令

在 `pyproject.toml` 的 `[project.scripts]` 中定义：

```bash
uv run mcp_server                   # 启动 MCP 服务器
uv run topic_analyzer_server        # 启动 Topic Analyzer
uv run content_generator_server     # 启动 Content Generator
uv run post_reviewer_server         # 启动 Post Reviewer
uv run shakespeare_orchestrator     # 运行编排器
```

### 主要依赖

- **crewai[tools]** (>=0.85.0): 多智能体框架
- **crewai-tools[mcp]**: MCP 集成
- **mcp** (>=1.14.0): 模型上下文协议
- **a2a-sdk** (>=0.3.0): A2A 协议实现
- **uvicorn** (>=0.30.0): ASGI 服务器
- **httpx** (>=0.24.0): 异步 HTTP 客户端
- **langfuse** (>=2.0.0): LLM 可观测性（可选）

完整依赖列表见 `pyproject.toml`。

## 架构说明

### A2A vs Flow 架构

| 方面 | Flow | A2A（本项目） |
|------|------|--------------|
| 部署 | 单进程 | 多进程 |
| 通信 | 函数调用 | HTTP/JSONRPC |
| 可扩展性 | 垂直扩展 | 水平扩展 |
| 故障隔离 | 无 | 服务级别 |
| 可观测性 | 基础 | OpenTelemetry + Langfuse |

A2A 架构以增加部署复杂度为代价，提供更好的可扩展性、故障隔离和可观测性。

## 故障排除

**端口冲突**: 服务自动检测可用端口。如需要，使用 `--port` 标志指定自定义端口。

**服务连接错误**: 确保在启动编排器之前所有服务都在运行。检查 `.env` 中的 URL 是否正确。

**编排器失败**:
- 验证 `.env` 中的 `OPENAI_API_KEY`
- 确认所有服务可访问
- 检查 `logs/` 中的服务日志（使用 `test.py --log` 时）

**依赖问题**: 运行 `uv sync` 确保所有包已安装。

## 可观测性（可选）

要启用 Langfuse 的 LLM 追踪，在 `.env` 中添加：

```bash
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_HOST=http://localhost:3000
```

追踪数据保存到 `test_results/run_*/langfuse_trace.json`。

## 参考资源

- [CrewAI 文档](https://docs.crewai.com)
- [A2A 协议](https://github.com/google/a2a)
- [Model Context Protocol](https://modelcontextprotocol.io)

## 快速参考

```bash
# 安装
uv sync
cp .env.example .env
# 在 .env 中添加 OPENAI_API_KEY

# 运行所有测试
python test.py --log

# 查看结果
cat test_results/run_*/x_post.md
```

## 许可证

本项目是 CrewAI 示例集合的一部分。
