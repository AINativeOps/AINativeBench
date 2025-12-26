# 基于 CrewAI + MCP 的 AI 书籍写作系统

使用 **CrewAI** 与 **模型上下文协议 (MCP)** 实现共享工具访问的自动化书籍写作系统。直接编排专业化 CrewAI crews 生成包含研究、写作和质量审查的完整书籍。

> **架构特点**：单进程编排，MCP 工具服务器为所有 CrewAI crews 提供统一工具访问。

## 目录

- [架构概览](#架构概览)
- [安装](#安装)
- [使用指南](#使用指南)
- [项目结构](#项目结构)
- [工作原理](#工作原理)
- [输出结果](#输出结果)
- [故障排除](#故障排除)
- [参考资料](#参考资料)

## 快速开始

```bash
# 1. 安装依赖
curl -LsSf https://astral.sh/uv/install.sh | sh
uv sync

# 2. 配置
cp .env.example .env
# 编辑 .env 添加 OPENAI_API_KEY 和 BOCHA_API_KEY

# 3. 运行自动化测试
python test.py
```

## 架构概览

系统由四个专业组件通过 HTTP/A2A 协议通信：

**系统架构：**
```
┌──────────────────────────────────────────────┐
│  编排器 (book_orchestrator)                  │
│  - 直接 crew 执行                            │
│  - 顺序工作流管理                            │
│  - 并发章节写作                              │
└────────────────┬─────────────────────────────┘
                 │ 直接 Python 调用
                 ↓
      ┌──────────┴─────────────┐
      │   CrewAI Crews         │
      │  (进程内)              │
      │  ┌──────────────────┐  │
      │  │ 大纲生成器       │  │
      │  │ 章节写作器       │  │
      │  │ 书籍审阅器       │  │
      │  └──────────────────┘  │
      └──────────┬─────────────┘
                 │ MCP SSE 协议
                 ↓
      ┌──────────────────────┐
      │  MCP 工具服务器      │
      │  (:8150)             │
      │  - 网络搜索          │
      │  - 文本分析          │
      │  - 质量工具          │
      └──────────────────────┘
```

**书籍生成工作流：**
1. **大纲生成器 Crew** - 使用 MCP 工具研究主题并创建 4-8 个章节结构
2. **章节写作器 Crew** - 使用 MCP 研究工具并发写作章节（分批处理）
3. **书籍审阅器 Crew** - 使用 MCP 分析工具执行质量保证
4. **保存结果** - 输出完整书籍和元数据到带时间戳的目录

## 安装

### 系统要求

- **Python**: >=3.10, <3.14
- **包管理器**: `uv`（推荐）
- **API 密钥**: 
  - OpenAI API 密钥（必需）
  - Bocha API 密钥（可选，用于网络搜索）
- **可选**: Langfuse 实例用于追踪

### 安装步骤

**1. 安装 uv 包管理器：**
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**2. 克隆并安装依赖：**
```bash
cd write_a_book_with_flows-A2A
uv sync
```

**3. 配置环境：**
```bash
cp .env.example .env
```

编辑 `.env`：
```bash
# 必需
OPENAI_API_KEY=sk-your-key-here
OPENAI_API_BASE=https://api.openai.com/v1
MODEL_NAME=gpt-4o-mini

# 可选：网络搜索功能
BOCHA_API_KEY=sk-your-bocha-key

# 由 MCP 服务器在启动时自动配置（无需手动编辑）
MCP_SERVER_URL=http://127.0.0.1:8150/sse  # MCP 自动检测可用端口

# 可选：Langfuse 追踪
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_HOST=http://localhost:3001
```

## 使用指南

### 快速开始：test.py

`test.py` 是自动化测试和执行的主要入口点。

**运行所有测试用例：**
```bash
python test.py

# 启用日志记录（保存所有输出）
python test.py --log
python test.py -l  # 简写形式
```

**执行流程：**
1. **预检查**：验证 `.env` 配置
2. **端口清理**：终止残留的 MCP 服务器进程
3. **MCP 启动**：启动 MCP 工具服务器（端口 8150+）
4. **测试执行**：对 `test_cases/` 中每个测试用例运行编排器
5. **结果收集**：将生成的书籍保存到 `test_results/run_YYYYMMDD_HHMMSS/`
6. **清理**：优雅地停止 MCP 服务器

**技术细节：**
- 使用 `uv run mcp_server` 将 MCP 服务器作为子进程启动
- 传递 `--no-update-env` 标志以防止端口冲突
- 为每个测试用例设置 4 小时超时以处理长时间运行的生成任务
- 启用 `--log` 时，日志保存到 `logs/test_run_YYYYMMDD_HHMMSS/`

---

### 手动模式：独立组件

用于开发或调试，可单独运行组件。

#### 1. MCP 工具服务器：mcp_server.py

通过模型上下文协议 (MCP) 使用服务器推送事件 (SSE) 向所有 CrewAI crews 提供可复用工具。

**启动：**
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

**使用时机**：必须在启动编排器之前运行。

#### 2. 编排器：book_orchestrator

协调完整工作流程。

**使用测试用例运行：**
```bash
uv run book_orchestrator ai_trends_2024
```

**执行内容：**
1. 从 `test_cases/<name>.json` 加载测试用例（主题、目标、标题）
2. 调用大纲生成器 Crew（进程内）
3. 调用章节写作器 Crew 处理所有章节（分批、并发）
4. 调用书籍审阅器 Crew（进程内）
5. 保存完整书籍、章节和元数据到 `test_results/run_*/`
6. 检索并保存 Langfuse 追踪（如果启用）

**前提条件**：MCP 服务器必须运行。

**注意**：此项目不包含 `main.py`。使用 `python test.py` 进行自动化测试，或使用 `uv run book_orchestrator <测试用例>` 进行手动执行。

## 项目结构

```
write_a_book_with_flows-MCP/
├── src/
│   ├── crews/                    # CrewAI crew 定义
│   │   ├── outline_generator/    # 大纲规划 crew
│   │   │   ├── outline_generator.py  # Crew 定义
│   │   │   └── config/           # Agent & task YAML 配置
│   │   ├── chapter_writer/       # 章节写作 crew
│   │   │   ├── chapter_writer_crew.py
│   │   │   └── config/
│   │   └── book_reviewer/        # 编辑审阅 crew
│   │       ├── review_book_crew.py
│   │       └── config/
│   │
│   ├── orchestrator/             # 工作流协调器
│   │   └── orchestrator.py       # 直接 crew 调用逻辑
│   │
│   ├── shared/                   # 共享工具
│   │   ├── types.py              # Pydantic 数据模型
│   │   └── server_config.py      # 端口管理辅助函数
│   │
│   └── tools/                    # MCP 工具服务器
│       └── mcp_server.py         # 工具定义 (FastMCP)
│
├── test_cases/                   # 测试输入
│   ├── ai_trends_2024.json
│   ├── blockchain_basics.json
│   ├── climate_tech.json
│   ├── python_web_dev.json
│   └── remote_work.json
│
├── test_results/                 # 生成的书籍
│   └── run_YYYYMMDD_HHMMSS/      # 每次运行的输出
│       ├── <书籍标题>.md          # 完整书籍
│       ├── metadata.json         # 书籍统计
│       ├── chapters/             # 单独章节
│       └── langfuse_trace.json   # 执行追踪（如果启用）
│   └── .current_run_id           # 当前运行 ID（供 MCP 服务器使用）
│
├── logs/                         # 可选服务器日志
│   └── test_run_YYYYMMDD_HHMMSS/
│
├── test.py                       # 主测试自动化
├── pyproject.toml                # 项目配置
├── .env.example                  # 环境模板
└── README.md                     # 说明文件
```

## 工作原理

### 步骤 1：大纲生成

**大纲生成器 Crew**：
1. 编排器直接调用 crew 并传入主题和目标
2. Crew 使用 `bocha_websearch_tool`（通过 MCP）研究主题
3. Crew 使用 `extract_keywords`（通过 MCP）识别关键主题
4. CrewAI 代理规划章节结构
5. 返回 BookOutline 对象，包含 4-8 个章节（每个章节包含标题和描述）

**代理：**
- 专家研究代理 - 网络研究
- 战略书籍结构架构师 - 大纲规划

**工具**：通过 MCPServerAdapter 连接到 MCP 服务器访问

### 步骤 2：章节写作（并发）

**章节写作器 Crew**：
1. 编排器多次调用 crew（每章一次）
2. Crew 接收章节大纲（标题 + 描述）
3. 使用 MCP 工具研究特定章节主题
4. 生成详细内容（目标约 3000 字）
5. 返回格式化的 Markdown

**执行方式：**
- 使用 `asyncio.gather()` 分批并发（默认：每次 4 章）
- crew 失败时自动重试（最多 2 次）
- 每个章节独立处理
- 所有 crews 共享同一个 MCP 服务器连接

**代理：**
- 专业章节研究代理 - 深度研究
- 专业章节内容写作器 - 内容生成

**工具**：通过 MCPServerAdapter 连接到 MCP 服务器访问

### 步骤 3：书籍审阅

**书籍审阅器 Crew**：
1. 编排器调用 crew 并传入完整书籍（所有章节）
2. Crew 使用 MCP 工具验证每个章节的 markdown 结构
3. 使用 MCP 工具检查字数
4. 使用 MCP 工具分析章节质量
5. 使用 MCP 工具评估内容一致性
6. 生成综合审阅报告

**代理：**
- 高级书籍编辑 - 质量保证

**工具**：通过 MCPServerAdapter 连接到 MCP 服务器访问

### 步骤 4：保存结果

**编排器**保存：
- 完整书籍（`<标题>.md`）
- 单独章节（`chapters/01_章节名.md` 等）
- 元数据 JSON（统计、大纲、审阅）
- Langfuse 追踪（如果配置）

## 输出结果

每次执行创建一个带时间戳的目录：

```
test_results/run_YYYYMMDD_HHMMSS/
├── 远程工作革命.md                  # 完整书籍
├── metadata.json                   # 统计和元数据
├── chapters/                       # 单独章节
│   ├── 01_引言.md
│   ├── 02_构建家庭办公室.md
│   └── ...
└── langfuse_trace.json             # 执行追踪（可选）
```

**metadata.json 包含：**
- 运行信息（ID、时间戳、测试用例名称）
- 书籍信息（标题、主题、目标）
- 统计数据（章节数、字数、平均值）
- 完整大纲
- 审阅反馈

**书籍输出示例：**
- 7-8 个章节
- 总计约 8,000-10,000 字
- 平均每章约 1,200 字
- 带标题、列表、示例的结构化 Markdown

## 故障排除

### 端口冲突

**检查端口使用：**
```bash
lsof -i :8150
```

**杀死特定进程：**
```bash
pkill -f mcp_server
```

**或使用 test.py（自动清理）：**
```bash
python test.py  # 自动清理端口
```

### 服务启动失败

**检查配置：**
- 验证 `.env` 存在且包含有效的 `OPENAI_API_KEY`
- Python 版本：`python3 --version`（必须是 3.10-3.13）
- 安装依赖：`uv sync`

**检查日志：**
- 每个服务器输出到终端
- 使用 `python test.py --log` 将日志保存到文件

### 测试执行错误

**检查结果：**
```bash
cat test_results/run_*/metadata.json
```

**常见问题：**
- 缺少 API 密钥（OpenAI 必需，Bocha 可选）
- API 速率限制
- 网络超时（在编排器中增加超时时间）
- 无效的测试用例 JSON

### 调试日志

**启用详细日志：**
```bash
python test.py --log
```

**日志保存到：**
```
logs/test_run_YYYYMMDD_HHMMSS/
├── mcp_server.log              # MCP 工具服务器输出
└── orchestrator_<测试>.log     # 每个测试的编排器执行日志（包含所有 crew 日志）
```

## 参考资料

- [CrewAI 文档](https://docs.crewai.com) - 多代理框架
- [A2A SDK 文档](https://github.com/google/a2a) - Agent-to-Agent 协议
- [MCP 协议](https://modelcontextprotocol.io) - 工具服务器协议
- [Langfuse](https://langfuse.com) - LLM 追踪和可观测性
- [Bocha API](https://api.bochaai.com) - 网络搜索 API

---

**项目状态**：生产就绪的自动化书籍写作系统，采用 CrewAI + MCP 架构、直接 crew 调用、并发处理和全面质量保证。
