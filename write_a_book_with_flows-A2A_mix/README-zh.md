# A2A 图书写作系统 - 混合框架实现

使用 **A2A (Agent-to-Agent)** 架构的分布式图书写作系统，集成三种不同的 AI 框架：**AutoGen**（大纲生成）、**CrewAI**（章节写作）和 **LangGraph**（书籍审阅）。展示异构代理如何通过标准化的 HTTP/A2A 协议进行协作。

> **框架集成**：展示 AutoGen、CrewAI 和 LangGraph 在统一多代理工作流中的实际集成。

## 目录

- [架构概览](#架构概览)
- [安装](#安装)
- [使用指南](#使用指南)
  - [快速开始：test.py](#快速开始testpy)
  - [手动模式：独立组件](#手动模式独立组件)
- [项目结构](#项目结构)
- [组件详情](#组件详情)
- [输出结果](#输出结果)
- [模板定制](#模板定制)
- [故障排除](#故障排除)
- [参考资料](#参考资料)

## 快速开始

```bash
# 1. 安装依赖
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync

# 2. 配置
cp .env.example .env
# 编辑 .env 并添加你的 OPENAI_API_KEY

# 3. 运行
python3 test.py
```

## 架构概览

模板架构包含以下组件：

**核心组件：**
- **编排器（Orchestrator）**：协调工作流执行和管理代理交互
- **A2A 服务器**：运行专业化代理的独立服务（AutoGen/CrewAI/LangGraph）
- **MCP 工具服务器**：通过模型上下文协议为所有代理提供可复用工具
- **测试自动化**：管理服务生命周期和验证

**框架分配：**
- **大纲生成器**（端口 10001）：AutoGen 代理用于结构化研究和规划
- **章节写作器**（端口 10002）：CrewAI crew 用于内容生成
- **书籍审阅器**（端口 10003）：LangGraph 状态机用于质量保证

**服务通信：**

```
┌──────────────────────────────────────────────────────┐
│  Orchestrator (a2a_orchestrator)                     │
│  - 工作流协调                                          │
│  - 任务分配                                           │
│  - 结果聚合                                           │
└────────────────┬─────────────────────────────────────┘
                 │ HTTP + A2A Protocol
                 ↓
    ┌────────────┴────────────┬────────────────┐
    │                         │                │
    ↓                         ↓                ↓
┌──────────┐           ┌─────────────┐   ┌──────────┐
│  大纲    │           │    章节     │   │   书籍   │
│  :10001  │           │   :10002    │   │  :10003  │
└──────────┘           └─────────────┘   └──────────┘
  AutoGen                 CrewAI           LangGraph
  (研究)                  (写作)            (审阅)
```

**示例工作流**（图书写作）：
1. 生成 4–8 个章节的大纲
2. 分批并发写作各章节
3. 对成书进行质量与一致性审阅

每个代理独立运行，拥有各自的专业能力。

## 安装

### 系统要求

- **Python**: >=3.10, <3.14
- **包管理器**: `uv`（推荐）或 `pip`
- **OpenAI API Key**: LLM 调用所需

### 安装步骤

**1. 安装 uv 包管理器：**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**2. 克隆并安装依赖：**
```bash
git clone <your-repo-url>
cd write_a_book_with_flows-A2A_mix
uv sync
```

**3. 配置环境变量：**
```bash
cp .env.example .env
```

编辑 `.env` 并设置关键变量（完整清单见 `.env.example`）：
```bash
# 必需
OPENAI_API_KEY=sk-your-actual-key-here
OPENAI_API_BASE=https://api.openai.com/v1
MODEL_NAME=gpt-4o

# 由服务器在启动时自动配置（无需手动编辑）
MCP_SERVER_URL=http://127.0.0.1:8150/sse  # MCP 自动检测可用端口
OUTLINE_GENERATOR_URL=http://localhost:10001
CHAPTER_WRITER_URL=http://localhost:10002
BOOK_REVIEWER_URL=http://localhost:10003

# 可选：Web 搜索
BOCHA_API_KEY=sk-...

# 可选：启用追踪（需要 Langfuse 实例）
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_HOST=http://localhost:3001
```

**4. 验证安装：**
```bash
python3 test.py
```

这将验证配置并运行示例工作流。

## 使用指南

### 快速开始：test.py

`test.py` 是运行完整图书写作系统的主要入口点，提供自动化的服务管理。

**运行所有测试用例：**
```bash
python3 test.py

# 启用日志（保存所有服务器输出）
python3 test.py --log
python3 test.py -l  # 简写形式
```

**执行流程：**
1. **预检查**：验证 `.env` 配置和必需的 API 密钥
2. **端口清理**：终止所需端口上的所有残留进程（8150+, 10001-10003）
3. **服务启动**：启动所有 4 个服务器（MCP、AutoGen 大纲、CrewAI 章节、LangGraph 审阅）
4. **服务验证**：确认每个服务器在分配的端口上正常响应
5. **测试执行**：按顺序运行 `test_cases/` 中每个测试用例的编排器
6. **结果收集**：将生成的书籍保存到 `test_results/run_YYYYMMDD_HHMMSS/`
7. **清理**：完成后优雅地终止所有服务

**技术细节：**
- 使用 `uv run <服务器名>` 将每个服务器作为子进程启动
- 传递 `--no-update-env` 标志以防止启动时的端口冲突
- 为每个测试用例设置 4 小时超时以处理长时间运行的生成任务
- 启用 `--log` 时，日志保存到 `logs/test_run_YYYYMMDD_HHMMSS/`

---

### 手动模式：独立组件

用于开发或调试，可单独运行组件。

#### 1. MCP 工具服务器：mcp_server.py

通过模型上下文协议 (MCP) 使用服务器推送事件 (SSE) 向所有代理（AutoGen/CrewAI/LangGraph）提供可复用工具。

**启动服务器：**
```bash
uv run mcp_server

# 指定自定义端口
uv run mcp_server --port 8200

# 阻止 .env 更新
uv run mcp_server --no-update-env
```

**行为：**
- 从 8150 开始自动检测第一个可用端口
- 更新 `.env` 中的 `MCP_SERVER_URL=http://127.0.0.1:<port>/sse`
- 通过 `/sse` 端点暴露工具

**可用工具：**
- `bocha_websearch_tool` - 使用 Bocha API 进行网络搜索（需要 BOCHA_API_KEY）
- `extract_keywords` - 使用 TF-IDF 从文本中提取前 N 个关键词
- `count_words` - 字数统计（段落、句子、平均词长）
- `analyze_chapter_quality` - 质量指标（字数、标题结构）
- `validate_markdown_structure` - 检查 markdown 语法和标题层次
- `check_content_consistency` - 验证文本段落间的术语使用
- `create_table_of_contents` - 从 markdown 标题生成目录
- `combine_chapters_to_book` - 将章节合并为单个文档

**配置选项：**
- `--port`: 服务器端口（默认：从 8150 自动检测）
- `--host`: 绑定地址（默认：127.0.0.1）
- `--no-update-env`: 跳过 .env 修改

**使用时机**：必须在启动任何 A2A 代理服务器之前运行。

---

#### 2. A2A 代理服务器

每个代理服务器独立运行。它们会自动配置端口并更新 `.env`。

**启动大纲生成器（AutoGen）：**
```bash
uv run outline_server
```
- 默认端口：`10001`
- 框架：AutoGen 多代理系统
- 功能：研究主题并生成结构化书籍大纲（4–8 章）
- 代理：研究代理 + 规划代理

**启动章节写作器（CrewAI）：**
```bash
uv run chapter_server
```
- 默认端口：`10002`
- 框架：CrewAI crew
- 功能：编写详细章节（约 3000 字）并进行研究和示例
- 代理：研究代理 + 内容写作器

**启动书籍审阅器（LangGraph）：**
```bash
uv run reviewer_server
```
- 默认端口：`10003`
- 框架：LangGraph 状态机
- 功能：多步骤质量审查和一致性检查
- 工作流：结构验证 → 质量分析 → 一致性检查

**所有服务器的选项：**
```bash
uv run <服务器名> --host localhost --port <自定义端口> --no-update-env
```

**使用时机**：开发、测试单个代理或调试代理行为。

---

#### 3. 编排器：book_orchestrator

通过 HTTP 调用 A2A 代理来协调图书写作工作流。

**运行编排器：**
```bash
uv run book_orchestrator <测试用例名称>

# 示例
uv run book_orchestrator python_web_dev
uv run book_orchestrator ai_trends_2024
```

**可用测试用例（见 `test_cases/`）：**
- `python_web_dev`
- `ai_trends_2024`
- `climate_tech`
- `remote_work`
- `blockchain_basics`

**执行内容：**
1. 基于主题/目标/标题生成大纲（章节）
2. 分批并发写作章节
3. 审阅完整书籍
4. 将结果保存到 `test_results/run_YYYYMMDD_HHMMSS/`
5. 生成 Langfuse 追踪（如果已配置）

**前提条件**：在启动编排器之前，所有 4 个服务器（MCP + 3 个代理）必须运行。

**注意**：此项目不包含 `main.py`。使用 `python3 test.py` 进行自动化测试，或使用 `uv run book_orchestrator <测试用例>` 进行手动执行。

## 项目结构

```
write_a_book_with_flows-A2A_mix/
├── src/
│   ├── a2a_servers/           # A2A 服务器实现
│   │   ├── outline_generator/ # 大纲生成服务
│   │   ├── chapter_writer/    # 章节写作服务
│   │   └── book_reviewer/     # 成书审阅服务
│   ├── orchestrator/          # 工作流编排
│   │   └── orchestrator.py    # 编排器逻辑（CLI: book_orchestrator）
│   ├── shared/                # 共享类型与配置
│   │   ├── types.py           # 书写相关数据模型
│   │   └── server_config.py   # 端口与 .env 更新
│   └── tools/                 # MCP 工具服务器
│       └── mcp_server.py      # 工具实现
├── test_cases/                # 测试用例（topic/goal/title）
├── test_results/              # 执行结果
│   └── batch_process_traces.py# 追踪后处理脚本（可选）
├── test.py                    # 自动化测试脚本
├── pyproject.toml             # 项目配置与 CLI 入口
└── .env.example               # 环境变量模板
```


## 输出结果

每次运行在 `test_results/` 中创建带时间戳的目录：

```
test_results/run_YYYYMMDD_HHMMSS/
├── <Book_Title>.md        # 合成的整书 Markdown
├── chapters/              # 各章节文件
│   ├── 01_<chapter>.md
│   └── ...
├── metadata.json          # 运行信息、书籍信息、统计、提纲、审阅
└── langfuse_trace.json    # 追踪（若启用）
```

## 故障排除

**端口冲突：**
```bash
# 检查端口是否被占用
lsof -i :10001 -i :10002 -i :10003 -i :8150

# 如需要，杀死进程
pkill -f outline_server
pkill -f chapter_server
pkill -f reviewer_server
pkill -f mcp_server
```

**服务启动问题：**
- 验证 `.env` 有有效的 `OPENAI_API_KEY`
- 检查每个服务终端的日志
- 确保 Python 版本是 3.10-3.13
- 运行 `uv sync` 更新依赖

**测试失败：**
- 查看 `test_results/session_*/execution_summary.json` 了解错误
- 检查服务日志查找 API 错误或超时
- 验证测试用例数据文件在 `test_cases/` 中存在

## 附加资源

- [CrewAI 文档](https://docs.crewai.com)
- [A2A SDK 文档](https://github.com/google/a2a)
