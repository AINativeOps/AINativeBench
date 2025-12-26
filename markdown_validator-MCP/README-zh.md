# Markdown 验证器

基于 CrewAI 代理和 MCP (Model Context Protocol) 架构的 Markdown 文档语法检查工具。系统使用 PyMarkdown 进行验证，并通过 LLM 驱动的代理进行分析和报告。

## 🏗️ 架构说明

本项目采用 **MCP SSE (Server-Sent Events) 架构**：

```
┌─────────────────┐       HTTP/SSE        ┌──────────────────┐
│   主应用        │ ◄──────────────────► │   MCP 服务器     │
│  (main.py)      │    工具请求            │  (mcp_server.py) │
└─────────────────┘                       └──────────────────┘
         │                                         │
         │                                         │
         ▼                                         ▼
  CrewAI 代理                              Markdown 验证
  任务执行                                      工具
```

**架构优势：**
- 工具作为独立服务隔离
- 自动端口检测避免冲突
- MCP 服务器可独立更新

## 📁 项目结构

```
markdown_validator-MCP/
├── src/markdown_validator/
│   ├── main.py              # 主验证程序
│   ├── crew.py              # CrewAI crew 配置（含 MCP 适配器）
│   ├── app.py               # Web 界面（Streamlit）
│   ├── api_server.py        # REST API 服务器
│   ├── tools/
│   │   └── mcp_server.py    # MCP 服务器（提供验证工具）
│   └── config/
│       ├── agents.yaml      # 代理定义
│       └── tasks.yaml       # 任务定义
├── test.py                  # 自动化测试运行器（管理 MCP 服务器）
├── test_cases/              # 测试 markdown 文件
└── test_results/            # 验证结果输出
```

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
# MCP_SERVER_URL 将自动生成，无需手动设置

# Langfuse 配置（用于执行追踪）
LANGFUSE_SECRET_KEY=your_secret_key
LANGFUSE_PUBLIC_KEY=your_public_key
LANGFUSE_HOST=http://localhost:3001
```

## 🚀 使用方式

所有使用方式都需要 MCP 服务器运行，但 `test.py` 会自动管理服务器。

### 方式一：自动化测试（推荐）

**适用场景**：批量验证、CI/CD 流程

**说明**：`test.py` 管理完整的 MCP 服务器生命周期并运行所有测试用例。

```bash
uv run test.py
```

**工作流程**：
1. 在可用端口启动 MCP 服务器（自动检测）
2. 更新 `.env` 中的 `MCP_SERVER_URL`
3. 遍历 `test_cases/` 中的所有 `.md` 文件
4. 对每个文件：
   - 使用文件路径调用 `main.py`
   - 捕获验证结果
   - 与真实结果对比（如果可用）
   - 计算准确度分数
5. 优雅停止 MCP 服务器

**输出**：结果保存到 `test_results/{timestamp}_{filename}/`

### 方式二：手动命令行

**适用场景**：单文件验证、调试、开发

**说明**：分别运行 MCP 服务器和主程序以实现更精细的控制。

#### 终端 1：启动 MCP 服务器

```bash
uv run mcp_server

# 预期输出：
# 🔍 Auto-detected available port: 8150
# ✅ Updated .env file: MCP_SERVER_URL=http://127.0.0.1:8150/sse
# 🚀 Starting MCP server on 127.0.0.1:8150
```

**保持此终端运行。**

#### 终端 2：运行验证

```bash
uv run src/markdown_validator/main.py <markdown文件路径>

# 示例：
uv run src/markdown_validator/main.py test_cases/01_headings.md
uv run src/markdown_validator/main.py my_document.md
```

**输出**：结果保存到 `test_results/{timestamp}_{filename}/`

---

### 核心组件

#### `mcp_server.py`
**用途**：以 MCP 工具形式提供 markdown 验证功能

**核心功能**：
- 自动检测可用端口（从 8150 开始）
- 更新 `.env` 中的 `MCP_SERVER_URL`
- 暴露 `markdown_validation_tool()` 函数
- 使用 PyMarkdown API 进行语法检查

**命令行选项**：
```bash
uv run mcp_server --host 127.0.0.1 --port 8150
```

#### `main.py`
**用途**：使用 CrewAI 代理的主验证协调器

**工作流程**：
1. 加载 markdown 文件内容
2. 从 `.env` 读取 `MCP_SERVER_URL`
3. 初始化 CrewAI 代理（验证器 + 分析器）
4. 代理使用 MCP 工具验证语法
5. 生成结构化验证报告（JSON）
6. 保存带有执行元数据的结果

**使用的代理**：
- **验证器代理**：调用 MCP 验证工具
- **分析器代理**：解释结果并格式化输出

**命令行用法**：
```bash
uv run src/markdown_validator/main.py <markdown文件>
```

#### `test.py`
**用途**：带 MCP 服务器生命周期管理的自动化测试运行器

**实现方式**：
- 以子进程方式启动 MCP 服务器
- 等待服务器初始化（端口检测）
- 顺序执行所有测试用例
- 使用 `scoring.py` 与真实结果对比
- 完成后优雅终止服务器

**命令行用法**：
```bash
uv run test.py
```

### 方式三：Web 界面

**适用场景**：非技术用户、交互式验证

#### 终端 1：启动 MCP 服务器
```bash
uv run mcp_server
```

#### 终端 2：启动 Web 界面
```bash
streamlit run src/markdown_validator/app.py
```

访问 `http://localhost:8501`

### 方式四：API 服务

**适用场景**：系统集成、程序化访问

#### 终端 1：启动 MCP 服务器
```bash
uv run mcp_server
```

#### 终端 2：启动 API 服务器
```bash
python -m src.markdown_validator.api_server
```

**端点**：
- `GET /health` - 健康检查
- `POST /validate_markdown/` - 提交文件进行验证

## 🧪 测试

### 自动化测试套件

```bash
uv run test.py
```

运行 `test_cases/` 目录中的全部 62 个测试用例，涵盖：
- 基础 markdown 元素（标题、列表、代码块、链接、图片）
- 复杂嵌套结构
- 真实文档模式
- GitHub README 和博客文章风格

### 手动测试

需要 MCP 服务器运行：

```bash
# 终端 1
uv run mcp_server

# 终端 2
uv run src/markdown_validator/main.py test_cases/01_headings.md
uv run src/markdown_validator/main.py test_cases/55_comprehensive_basic.md
```

## ⚙️ 配置

### 环境变量

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `OPENAI_API_KEY` | 必需 | 你的 OpenAI API 密钥 |
| `OPENAI_API_BASE` | `https://api.openai.com/v1` | API 端点 |
| `MODEL_NAME` | `gpt-4` | 使用的 LLM 模型 |
| `MCP_SERVER_URL` | 自动生成 | MCP 服务器 URL（由 `mcp_server.py` 设置） |
| `MCP_HOST` | `127.0.0.1` | MCP 服务器主机（可选） |
| `MCP_PORT` | 自动检测 | MCP 服务器端口（可选） |
| `LANGFUSE_SECRET_KEY` | 可选 | Langfuse 密钥（用于追踪） |
| `LANGFUSE_PUBLIC_KEY` | 可选 | Langfuse 公钥（用于追踪） |
| `LANGFUSE_HOST` | `http://localhost:3001` | Langfuse 服务器 URL |

### 自定义端口配置

如果需要指定端口：

```bash
# 在自定义端口启动 MCP 服务器
uv run mcp_server --port 9000

# 或使用环境变量
MCP_PORT=9000 uv run mcp_server
```

MCP 服务器将自动更新 `.env` 文件中的正确 URL。

## 重要注意事项

### ⚠️ API 密钥安全
- 不要将 `.env` 文件提交到代码库
- 确保 API 密钥有效且有足够额度

### 🔧 常见问题

**1. "无法连接到 MCP 服务器"**

**解决方案**：确保先启动 MCP 服务器

```bash
# 终端 1：启动 MCP 服务器
uv run mcp_server

# 终端 2：运行你的命令
uv run src/markdown_validator/main.py your_file.md
```

**2. 端口 8123 已被占用**

**解决方案**：MCP 服务器会自动检测并使用可用端口

```bash
# MCP 服务器将自动尝试 8124, 8125 等
uv run mcp_server

# 输出将显示实际端口：
# 🔍 Auto-detected available port: 8124
# ✅ Updated .env file: MCP_SERVER_URL=http://127.0.0.1:8124/sse
```

**3. 模块导入错误**
```bash
# 确保在项目根目录执行命令
# 确保虚拟环境已激活
source .venv/bin/activate
```

**4. API 连接失败**
- 检查网络连接
- 验证 API 密钥是否正确
- 确认 API 服务是否可用

**5. MCP 服务器无法停止**

如果 MCP 服务器无法优雅停止：
```bash
# 查找并杀死进程
lsof -i :8123  # 查找 PID
kill -9 <PID>  # 强制杀死

# 或杀死所有 Python 进程（谨慎使用）
pkill -f mcp_server
```

### 📊 输出格式

验证结果为 JSON 格式，包含：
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

### 📈 使用 Langfuse 执行追踪

项目集成了 **Langfuse** 以实现全面的执行追踪和可观测性。

**追踪内容：**
- CrewAI 代理执行流程
- LLM API 调用和响应
- 工具调用
- 执行时间和性能指标

**输出文件**（保存在 `test_results/{timestamp}_{filename}/` 目录）：
- `execution_info.json` - 包含 trace_id，可链接到 Langfuse UI
- `langfuse_trace.json` - 完整的追踪数据（如果获取成功）
- `langfuse_trace_error.txt` - 追踪获取失败时的错误详情
- `no_trace_info.txt` - 追踪不可用时创建

**优势：**
- 🔍 调试复杂的代理工作流
- 📊 监控 LLM 性能和成本
- 🐛 识别瓶颈和错误
- 📝 审计完整的执行历史

**设置步骤：**
1. 安装 Langfuse 服务器（或使用云版本）
2. 在 `.env` 文件中配置环境变量
3. 执行时自动捕获追踪数据
4. 使用 `execution_info.json` 中的 trace_id 在 Langfuse UI 中查看追踪

**注意：** Langfuse 是可选的。如果未配置，应用程序将正常工作，只是没有追踪功能。

### 🚀 性能说明

- 大文件可能需要更多处理时间
- Web 界面超时：5 分钟
- MCP 服务器连接超时：30 秒
- 建议文件大小：< 1MB

## 🛠️ 开发

### 分别运行组件

```bash
# 终端 1：MCP 服务器
uv run mcp_server --port 8150

# 终端 2：主应用
uv run src/markdown_validator/main.py test_cases/your_file.md
```

### CI/CD 集成

```bash
uv run test.py  # 自动服务器管理
```

### 添加新测试用例

1. 添加 `.md` 文件到 `test_cases/`
2. （可选）在 `ground_truth/{filename}.json` 创建真实结果
3. 运行 `uv run test.py` 进行验证

## 📚 其他资源

- **`START_HERE.md`**: MCP 架构快速入门指南
- **`MIGRATION_SUMMARY.md`**: MCP 迁移详细说明
- **`TEST_PY_DESIGN_PATTERN.md`**: 测试自动化模式文档

## 退出环境

使用完毕后记得退出虚拟环境：

```bash
deactivate
```

## 验证能力

验证器使用 PyMarkdown 规则检测问题：

- 标题格式和层级
- 代码块语法
- 链接和图片格式
- 列表结构和缩进
- 行间距和空白字符
- 引用块格式
- 表格结构

参考 [PyMarkdown 文档](https://github.com/jackdewinter/pymarkdown) 了解完整规则集。

## 许可证

MIT License

## 贡献

欢迎贡献。提交 Pull Request 时请附带测试用例。