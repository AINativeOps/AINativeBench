# Markdown 验证器

基于 CrewAI 的智能 Markdown 文档语法检查工具，可以自动检测语法错误并提供修改建议。

## 环境要求

- Python 3.10 - 3.13
- uv 包管理器

## 快速开始

### 1. 环境配置

```bash
# 创建虚拟环境
uv venv

# 激活环境
source .venv/bin/activate  # Linux/Mac
# 或
.venv\Scripts\activate     # Windows

# 安装依赖
uv sync
```

### 2. 配置 API 密钥

创建 `.env` 文件并添加以下配置：

```env
OPENAI_API_KEY=your_openai_api_key_here
OPENAI_API_BASE=https://api.openai.com/v1
MODEL_NAME=gpt-4

# Langfuse 跟踪配置（可选，用于执行追踪和性能监控）
LANGFUSE_SECRET_KEY=your_secret_key
LANGFUSE_PUBLIC_KEY=your_public_key
LANGFUSE_HOST=http://localhost:3001
```

> **注意**：Langfuse 配置是可选的。如果不配置，程序仍然可以正常运行，只是不会生成 trace 数据。

## 项目结构

```
.
├── src/markdown_validator/     # 主源代码目录
│   ├── main.py               # 命令行入口，运行基于 Crew 的验证流程
│   ├── crew.py               # CrewAI 智能体、任务与流程配置
│   ├── app.py                # Streamlit Web 界面
│   ├── api_server.py         # Web 界面使用的 FastAPI 后端
│   └── tools/                # 自定义工具目录
│       └── markdownTools.py  # Markdown 校验工具封装
├── test.py                   # 批量验证 test_cases/ 全部文件的辅助脚本
├── test_cases/               # 示例 Markdown 测试文件（包含各种格式问题）
├── ground_truth/             # 测试用例的预期验证结果（用于评分）
├── scoring.py                # 验证结果评分模块
├── test_results/             # CLI 运行时自动创建的输出目录
├── pyproject.toml            # 项目依赖配置
└── .env.example              # 环境配置示例文件
```

## 使用方式

项目提供三种使用方式，选择最适合你的：

### 方式一：命令行（推荐初学者）

验证单个文件：

```bash
uv run src/markdown_validator/main.py your_file.md
```

使用测试文件体验：

```bash
uv run src/markdown_validator/main.py test_cases/01_headings.md
```

**`main.py` 工作流程简介**：

- **输入**：从命令行读取第一个位置参数作为 Markdown 文件路径 (`sys.argv[1]`)。
- **执行**：调用 `src/markdown_validator/crew.py` 中定义的 `MarkDownValidatorCrew().crew().kickoff()` 启动 CrewAI 流程。
- **验证过程**：使用 PyMarkdown API 扫描 Markdown 文件的语法问题并格式化结果。
- **评分功能**：自动与标准答案（ground truth）对比计算准确度评分。
- **Langfuse 追踪**：自动为每次执行创建 trace，记录 CrewAI 和 LLM 调用的详细信息。
- **产物**：每次运行会在 `test_results/<timestamp>_<filename>/` 下生成：
  - `summary.json` - 执行摘要（包含状态和评分）
  - `execution_info.json` - 执行元数据（包含 trace_id）
  - `validation_result.json` - 验证结果详情（JSON 格式）
  - `langfuse_trace.json` - 完整的 Langfuse trace 数据（如果配置了 Langfuse）
- **控制台输出**：会直接打印 JSON 总结和 Langfuse trace ID，方便快速查看问题。

> **提示**：如需保持输出目录整洁，可手动清理 `test_results/` 中旧的时间戳文件夹。

**输出位置**：结果保存在 `test_results/` 目录下，按时间戳命名的文件夹中。

### 方式二：Web 界面（推荐普通用户）

```bash
streamlit run src/markdown_validator/app.py
```

访问 `http://localhost:8501`，上传文件即可开始验证。

### 方式三：API 服务（推荐开发者）

```bash
# 启动 API 服务器
python -m src.markdown_validator.api_server
```

API 地址：`http://localhost:8000`

- 健康检查：`GET /health`
- 文件验证：`POST /validate_markdown/`

## 测试验证

### 运行所有测试用例

```bash
uv run test.py  # 或在激活虚拟环境后运行 python test.py
```

运行 `test.py` 会遍历 `test_cases/` 目录中的全部 Markdown 文件（排除 README 文件），对每个文件依次执行 `uv run src/markdown_validator/main.py <file>`。每个文件会在 `test_results/` 下生成独立的时间戳文件夹。如需提前终止，按 `Ctrl+C`。

**`test.py` 工作原理**：
- 扫描 `test_cases/` 目录中的所有 `.md` 文件
- 排除 README 文件以减少处理开销
- 通过相同的 CLI 接口执行每个文件的验证
- 显示每个测试用例的进度和结果
- 适用于批量测试和评估验证器性能

### 单独测试特定问题类型

```bash
# 测试标题格式
uv run src/markdown_validator/main.py test_cases/01_headings.md

# 测试水平分割线
uv run src/markdown_validator/main.py test_cases/02_horizontal_rules.md

# 测试排版元素
uv run src/markdown_validator/main.py test_cases/03_typographic.md

# 测试强调格式
uv run src/markdown_validator/main.py test_cases/04_emphasis.md

# 测试块引用
uv run src/markdown_validator/main.py test_cases/05_blockquotes.md
```

## 重要注意事项

### ⚠️ API 密钥安全
- 不要将 `.env` 文件提交到代码库
- 确保 API 密钥有效且有足够额度

### 🔧 常见问题

**1. 模块导入错误**
```bash
# 确保在项目根目录执行命令
# 确保虚拟环境已激活
source .venv/bin/activate
```

**2. API 连接失败**
- 检查网络连接
- 验证 API 密钥是否正确
- 确认 API 服务是否可用

**3. Web 界面无法连接后端**
使用 Web 界面时，需要同时运行 API 服务器：
```bash
# 终端 1：启动 API 服务
python -m src.markdown_validator.api_server

# 终端 2：启动 Web 界面
streamlit run src/markdown_validator/app.py
```

### 📊 输出格式

每次执行会在 `test_results/<timestamp>_<filename>/` 目录生成以下文件：

#### 1. `validation_result.json` - 验证结果

包含：
- `issues`: 问题列表，每个问题包含行号、列号、描述和严重程度
- `summary`: 问题总结

示例：
```json
{
  "issues": [
    {
      "line": 5,
      "column": 1,
      "description": "标题后缺少空格",
      "severity": "error"
    }
  ],
  "summary": "发现 1 个格式问题需要修复"
}
```

#### 2. `execution_info.json` - 执行元数据

包含执行时间、成功状态、trace ID 等信息：
```json
{
  "input_file": "test_cases/perfect_markdown.md",
  "start_time": "2025-10-06T10:41:32.123456",
  "end_time": "2025-10-06T10:41:45.789012",
  "duration_seconds": 13.67,
  "success": true,
  "trace_id": "76fb745ebeb848d15246582de4942346"
}
```

#### 3. `langfuse_trace.json` - Langfuse 追踪数据（可选）

如果配置了 Langfuse，会包含完整的执行追踪信息：
- Agent 执行过程
- LLM 调用详情（输入/输出、token 使用量等）
- 工具使用记录
- 执行时间线

可以使用此文件或通过 Langfuse UI（访问 `LANGFUSE_HOST` 配置的地址）查看详细的执行追踪。

### 🚀 性能提示

- 大文件验证可能需要较长时间
- Web 界面默认超时时间为 5 分钟
- 建议单次验证文件大小不超过 1MB

### 🔍 Langfuse 追踪功能

项目集成了 Langfuse 用于执行追踪和性能监控：

**功能特性**：
- 自动追踪所有 CrewAI agent 执行过程
- 记录 LLM 调用详情（输入/输出、token 使用、延迟等）
- 提供完整的执行时间线和调用链
- 支持重试机制确保 trace 数据可靠保存

**配置方法**：
1. 在 `.env` 文件中添加 Langfuse 配置（见上方配置说明）
2. 确保 Langfuse 服务正在运行（本地部署或云服务）
3. 正常运行程序，trace 数据会自动保存

**查看 Trace**：
- 本地文件：`test_results/<timestamp>_<filename>/langfuse_trace.json`
- Langfuse UI：访问配置的 `LANGFUSE_HOST` 地址，使用 trace ID 查询

**容错设计**：
- 如果 Langfuse 未配置或服务不可用，程序仍能正常运行
- Trace 创建失败时会自动降级为无追踪模式
- 重试机制确保 trace 数据完整性（最多重试 5 次，间隔 2 秒）

## 退出环境

使用完毕后记得退出虚拟环境：

```bash
deactivate
```

## 支持的 Markdown 问题检测

- 标题格式和层级问题
- 代码块语法错误
- 链接格式问题
- 图片语法错误
- 列表格式问题
- 空行和缩进问题