# AI 驱动的书籍写作自动化系统

使用 **A2A (Agent-to-Agent)** 架构和专业化 CrewAI 代理的自动化书籍写作系统。系统将书籍生成任务分布到独立的 HTTP 服务中，协调大纲规划、并发章节写作和编辑审阅。

> **应用场景**：通过多代理工作流和自动质量保证生成基于研究的书籍。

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

**服务架构：**
```
┌─────────────────────────────────────────────────┐
│  编排器 (book_orchestrator)                     │
│  - 工作流协调                                    │
│  - 管理书籍生成流程                              │
│  - 处理并发章节写作                              │
└───────────┬─────────────────────────────────────┘
            │ HTTP + A2A 协议
            ↓
┌───────────┴─────────────────────────────────────┐
│                                                  │
│  ┌────────────┐  ┌─────────────┐  ┌──────────┐ │
│  │   大纲     │  │   章节      │  │   书籍   │ │
│  │  生成器    │  │   写作器    │  │  审阅器  │ │
│  │  :10001    │  │   :10002    │  │  :10003  │ │
│  └────────────┘  └─────────────┘  └──────────┘ │
│                                                  │
│  ┌────────────────────────────────────────────┐ │
│  │  MCP 工具服务器 (自动: 8150+)              │ │
│  │  - 网络搜索 (bocha_websearch_tool)         │ │
│  │  - 关键词提取                               │ │
│  │  - 质量分析工具                             │ │
│  └────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────┘
```

**书籍生成工作流：**
1. **大纲生成器** - 研究主题并创建 4-8 个章节结构
2. **章节写作器** - 并发写作章节（分批处理以提高可靠性）
3. **书籍审阅器** - 执行质量保证并生成审阅报告
4. **保存结果** - 输出完整书籍、元数据和追踪数据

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

# 由服务器在启动时自动配置（无需手动编辑）
MCP_SERVER_URL=http://127.0.0.1:8150/sse  # MCP 服务器自动检测可用端口
OUTLINE_GENERATOR_URL=http://localhost:10001
CHAPTER_WRITER_URL=http://localhost:10002
BOOK_REVIEWER_URL=http://localhost:10003

# 可选：Langfuse 追踪
LANGFUSE_SECRET_KEY=sk-lf-...
LANGFUSE_PUBLIC_KEY=pk-lf-...
LANGFUSE_HOST=http://localhost:3001
```

## 使用指南

### 快速开始

**运行所有 5 个测试用例的自动化测试：**
```bash
python test.py
```

**启用日志记录（保存所有服务器输出）：**
```bash
python test.py --log
```

这将：
1. 清理任何残留进程
2. 启动所有 4 个服务器（MCP、大纲、章节、审阅）
3. 顺序运行每个测试用例
4. 在 `test_results/` 中生成书籍
5. 显示通过/失败摘要
6. 优雅地停止所有服务器

### test.py - 自动化测试框架

`test.py` 是运行完整书籍生成流程的主要入口点。

**执行步骤：**
1. **预检查**：验证 `.env` 配置和必需的 API 密钥
2. **端口清理**：终止所需端口上的所有残留进程（8150+, 10001-10003）
3. **服务启动**：在后台启动所有 4 个服务器（MCP、大纲、章节、审阅）
4. **服务验证**：确认每个服务器在分配的端口上正常响应
5. **测试执行**：通过编排器顺序运行每个测试用例
6. **结果收集**：将生成的书籍保存到 `test_results/run_YYYYMMDD_HHMMSS/`
7. **清理**：完成后优雅地终止所有服务

**命令行选项：**
```bash
# 运行所有测试（输出到终端）
python test.py

# 启用日志（将所有服务器输出保存到 logs/）
python test.py --log
python test.py -l  # 简写形式
```

**工作原理：**
- 使用 `uv run <服务器名>` 将每个服务器作为子进程启动
- 监控进程健康状态和端口可用性
- 传递 `--no-update-env` 标志以防止启动时的端口冲突
- 为每个测试用例设置 4 小时超时以处理长时间运行的生成任务
- 启用 `--log` 时，日志保存在 `logs/test_run_YYYYMMDD_HHMMSS/`

**测试用例**（在 `test_cases/` 中）：
- `ai_trends_2024.json` - 7章 AI 趋势书籍
- `blockchain_basics.json` - 7章区块链指南
- `climate_tech.json` - 8章气候技术书籍
- `python_web_dev.json` - 8章 Python 网络开发指南
- `remote_work.json` - 8章远程工作最佳实践

**测试用例格式：**
```json
{
  "topic": "书籍主题",
  "goal": "目标受众和目标",
  "title": "书籍标题"
}
```

### 独立组件

用于开发或调试，可单独运行组件。

#### 1. MCP 工具服务器

通过模型上下文协议 (MCP) 使用服务器推送事件 (SSE) 向所有代理提供可复用工具。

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

#### 2. 大纲生成器

创建包含 4-8 个章节的结构化书籍大纲。

**启动：**
```bash
uv run outline_server
```

**功能：**
- 使用网络搜索进行主题研究
- 章节结构规划
- 为每个章节生成描述
- 输出：包含章节标题和描述的 JSON

**默认**：端口 10001

#### 3. 章节写作器

基于大纲写作详细章节。

**启动：**
```bash
uv run chapter_server
```

**功能：**
- 为每个章节进行深入研究
- 内容生成（目标：每章约 3000 字）
- 支持并发执行
- 使用 MCP 工具进行研究和分析

**默认**：端口 10002

#### 4. 书籍审阅器

执行编辑审阅和质量保证。

**启动：**
```bash
uv run reviewer_server
```

**功能：**
- Markdown 结构验证
- 字数验证
- 每章质量评估
- 内容一致性检查
- 生成综合审阅报告

**默认**：端口 10003

#### 5. 编排器

通过向 A2A 服务器发送 HTTP 请求来协调完整工作流程。

**使用测试用例运行：**
```bash
uv run book_orchestrator <测试用例名称>

# 示例
uv run book_orchestrator ai_trends_2024
```

**执行流程：**
1. **加载测试用例**：读取 `test_cases/<测试用例名称>.json`（主题、目标、标题）
2. **生成大纲**：使用主题和目标向大纲生成器发送 POST 请求
3. **写作章节**：向章节写作器为每个章节发送 POST 请求（分批，默认每次 4 章）
4. **审阅书籍**：将完整手稿发送给书籍审阅器
5. **保存结果**：将书籍、章节和元数据写入 `test_results/run_YYYYMMDD_HHMMSS/`
6. **生成追踪**：导出 Langfuse 追踪（如果已配置）

**配置：**
- 从 `.env` 读取服务器 URL（由服务器在启动时设置）
- 每个 HTTP 请求 20 分钟超时（处理长时间运行的 LLM 操作）
- crew 失败时自动重试（最多 2 次，通过 `MAX_CREW_RETRIES` 设置）

**前提条件**：编排器启动前所有 4 个服务器必须运行。

## 项目结构

```
write_a_book_with_flows-A2A/
├── src/
│   ├── a2a_servers/              # A2A 代理服务器
│   │   ├── outline_generator/    # 大纲规划代理
│   │   │   ├── __main__.py       # 服务器入口点
│   │   │   ├── agent.py          # 代理包装器
│   │   │   ├── agent_executor.py # A2A 任务处理器
│   │   │   └── outline_generator.py  # CrewAI crew 定义
│   │   ├── chapter_writer/       # 章节写作代理
│   │   └── book_reviewer/        # 编辑审阅代理
│   │
│   ├── orchestrator/             # 工作流协调器
│   │   └── orchestrator.py       # 主编排逻辑
│   │
│   ├── shared/                   # 共享工具
│   │   ├── types.py              # Pydantic 数据模型
│   │   └── server_config.py      # 端口管理辅助函数
│   │
│   └── tools/                    # MCP 工具服务器
│       └── mcp_server.py         # 工具定义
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
│       └── langfuse_trace.json   # 执行追踪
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

**大纲生成器** (`outline_server`)：
1. 从编排器接收主题和目标
2. 使用 `bocha_websearch_tool` 研究主题
3. 使用 `extract_keywords` 识别关键主题
4. CrewAI 代理规划章节结构
5. 返回包含 4-8 个章节的 JSON（每个章节包含标题和描述）

**代理：**
- 专家研究代理 - 网络研究
- 战略书籍结构架构师 - 大纲规划

### 步骤 2：章节写作（并发）

**章节写作器** (`chapter_server`)：
1. 接收章节大纲（标题 + 描述）
2. 研究特定章节主题
3. 生成详细内容（目标约 3000 字）
4. 返回格式化的 Markdown

**执行方式：**
- 分批并发（默认：每次 4 章）
- 失败自动重试
- 每个章节独立处理

**代理：**
- 专业章节研究代理 - 深度研究
- 专业章节内容写作器 - 内容生成

### 步骤 3：书籍审阅

**书籍审阅器** (`reviewer_server`)：
1. 接收完整书籍（所有章节）
2. 验证每个章节的 markdown 结构
3. 检查字数
4. 分析章节质量
5. 评估内容一致性
6. 生成综合审阅报告

**代理：**
- 高级书籍编辑 - 质量保证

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
lsof -i :8150 -i :10001 -i :10002 -i :10003
```

**杀死特定进程：**
```bash
pkill -f mcp_server
pkill -f outline_server
pkill -f chapter_server
pkill -f reviewer_server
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
├── outline_server.log          # 大纲生成日志
├── chapter_server.log          # 章节写作日志  
├── reviewer_server.log         # 书籍审阅日志
└── orchestrator_<测试>.log     # 每个测试的编排器执行日志
```

## 参考资料

- [CrewAI 文档](https://docs.crewai.com) - 多代理框架
- [A2A SDK 文档](https://github.com/google/a2a) - Agent-to-Agent 协议
- [MCP 协议](https://modelcontextprotocol.io) - 工具服务器协议
- [Langfuse](https://langfuse.com) - LLM 追踪和可观测性
- [Bocha API](https://api.bochaai.com) - 网络搜索 API

---

**项目状态**：生产就绪的自动化书籍写作系统，采用 A2A 架构、并发处理和全面质量保证。
