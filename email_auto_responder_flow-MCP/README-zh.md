# Email Auto Responder Flow（邮件自动回复系统）

基于 [crewAI](https://crewai.com) 构建的智能邮件处理系统，能够分析收件箱邮件并自动生成专业回复。该多智能体 AI 系统通过协作理解邮件上下文、分类优先级并起草合适的回复。

[English Documentation](./README.md)

## 🌟 特性

- **智能邮件分析**：自动按优先级和类型分类邮件
- **智能回复生成**：创建符合上下文的专业邮件草稿
- **Gmail 集成**：与 Gmail API 无缝连接，读取和起草邮件
- **MCP 架构**：基于 Model Context Protocol (MCP) 的 SSE 工具管理系统
- **自动端口检测**：MCP 服务器自动查找可用端口并更新配置
- **多种接口**：命令行、Web UI（Streamlit）和 REST API
- **批量处理**：全自动 MCP 服务器管理，单命令处理所有邮件
- **高级追踪**：Langfuse 集成提供完整的可观测性
- **灵活配置**：基于 YAML 的智能体和任务配置

## 📁 项目结构

```
email_auto_responder_flow/
├── src/email_auto_responder_flow/
│   ├── main.py              # CLI 入口点，处理单个邮件
│   ├── api_server.py        # Flask REST API 服务器
│   ├── app.py               # Streamlit Web 界面
│   ├── crew.py              # CrewAI 智能体定义和工作流（使用 MCP 适配器）
│   ├── config/
│   │   ├── agents.yaml      # 智能体配置
│   │   └── tasks.yaml       # 任务定义
│   └── tools/
│       ├── mcp_server.py    # MCP 服务器（SSE 协议，自动端口检测）
│       └── email_tool.py    # [已弃用] 旧版硬编码工具
├── test.py                  # 批量处理脚本（自动管理 MCP 服务器）
├── credentials.json         # Gmail API 凭证（需要自己提供）
├── token.json              # Gmail API 令牌（自动生成）
├── .env                    # 环境变量（MCP_SERVER_URL 自动更新）
├── test_results/           # 执行日志和追踪数据
├── MIGRATION_SUMMARY.md    # MCP 架构迁移详细文档
└── QUICK_START.md          # 快速入门指南
```

### 核心文件说明

#### 🔧 **mcp_server.py** - MCP 工具服务器
独立的工具服务器，通过 SSE (Server-Sent Events) 协议提供 Gmail 工具：
- **自动端口检测**：从 8123 开始查找可用端口（8123-8132）
- **自动更新 .env**：启动时自动更新 `MCP_SERVER_URL` 配置
- **暴露三个工具**：`fetch_new_emails`、`create_email_draft`、`get_gmail_thread`
- **命令行参数**：支持 `--host` 和 `--port` 自定义配置

#### 📝 **main.py** - 单邮件处理
处理单个邮件的 CLI 工具：
- **必需参数**：`--email-index` 指定要处理的邮件索引（从 0 开始）
- **MCP 连接**：自动连接到 MCP 服务器获取工具
- **生命周期管理**：使用上下文管理器确保 MCP 连接正确关闭
- **输出结果**：生成三个文件 `execution_log.json`、`inbox_email.json`、`draft_email.json`

#### 🔄 **test.py** - 批量自动化处理
全自动批量邮件处理脚本：
- **自动启动** MCP 服务器子进程
- **端口同步**：从 `.env` 读取实际端口并验证可用性
- **批量处理**：顺序处理所有收件箱邮件
- **自动关闭**：处理完成后优雅关闭 MCP 服务器（两阶段：terminate → kill）
- **零手动操作**：无需手动启动/停止 MCP 服务器

#### 🎭 **crew.py** - CrewAI 工作流
定义 AI 智能体协作流程：
- **MCPServerAdapter**：使用 MCP 适配器动态获取工具
- **环境变量重载**：自动读取最新的 `MCP_SERVER_URL`
- **两个智能体**：邮件分析器和回复生成器
- **三个任务**：获取邮件、分析分类、生成回复

## 🚀 安装

### 前置要求

- Python >=3.10 <3.14
- 有 API 访问权限的 Gmail 账户
- OpenAI API 密钥
- （可选）用于追踪的 Langfuse

### 步骤 1：安装 UV

本项目使用 [UV](https://docs.astral.sh/uv/) 进行依赖管理：

```bash
pip install uv
```

### 步骤 2：安装依赖

```bash
crewai install
```

或直接使用 uv：

```bash
uv sync
```

### 步骤 3：配置环境变量

复制 `env.example` 为 `.env` 并填入你的凭证：

```bash
cp env.example .env
```

必需的环境变量：

```bash
# OpenAI 配置（必需）
OPENAI_API_BASE=https://api.chatanywhere.tech/v1
OPENAI_API_KEY=sk-MJD2BLXdGS1xSAjvlGAZN2sJvoIsKzOH1UxTKxV3j2NoAYcC
MODEL_NAME=openai/gemini-2.5-flash-nothinking

# Gmail 配置（必需）
MY_EMAIL=your.email@gmail.com

# Langfuse 追踪（可选）
LANGFUSE_SECRET_KEY=sk-lf-6ddbd6c0-15be-44a9-b520-846c49e3efd7
LANGFUSE_PUBLIC_KEY=pk-lf-7e0dacc3-09c5-44f0-a795-162aeded62b2
LANGFUSE_HOST=http://localhost:3001

# Bocha 搜索 API（可选）
BOCHA_API_KEY=your_bocha_api_key
```

### 步骤 4：设置 Gmail API

1. 访问 [Google Cloud Console](https://console.cloud.google.com/)
2. 创建新项目或选择现有项目
3. 启用 Gmail API
4. 创建 OAuth 2.0 凭证（桌面应用）
5. 下载凭证文件并保存为项目根目录下的 `credentials.json`
6. 首次运行会打开浏览器进行 OAuth 授权
7. 授权后会自动生成 `token.json`

详细指南：[Gmail API 快速入门](https://developers.google.com/gmail/api/quickstart/python)

## 📖 使用方法

### ⚠️ **重要：关于 MCP 服务器**

本项目使用 **MCP (Model Context Protocol) SSE 架构**进行工具管理。根据不同的使用场景，MCP 服务器的启动方式不同：

- **批量处理（test.py）**：✅ **完全自动化**，无需手动操作
- **单邮件处理（main.py）**：⚠️ 需要手动启动 MCP 服务器
- **Web UI**：⚠️ 需要手动启动 MCP 服务器和 API 服务器

---

### 方法 1：批量处理 - **推荐使用** ⭐

**最简单的方式，全自动化！**

```bash
# 一行命令处理所有邮件，MCP 服务器自动管理
uv run test.py
```

**自动执行流程：**
1. 🚀 自动启动 MCP 服务器
2. 🔍 自动检测可用端口（8123-8132）
3. 📝 自动更新 `.env` 文件中的 `MCP_SERVER_URL`
4. ⏳ 验证端口就绪（TCP 连接测试）
5. 🔗 更新运行时环境变量
6. 📧 顺序处理所有收件箱邮件
7. 🛑 自动优雅关闭 MCP 服务器

**环境变量支持：**
```bash
# 自定义主机
MCP_HOST=0.0.0.0 uv run test.py

# 指定端口（如果被占用会自动切换）
MCP_PORT=9000 uv run test.py
```

**输出示例：**
```
🚀 Starting MCP server: python src/email_auto_responder_flow/tools/mcp_server.py --host 127.0.0.1
⏳ Waiting for MCP server to start...
📝 Detected MCP server port from .env: 8124
⏳ Waiting for MCP server to be ready at 127.0.0.1:8124...
✅ MCP server is ready at http://127.0.0.1:8124
🔗 Using MCP server URL: http://127.0.0.1:8124/sse

============================================================
📧 Email Auto Responder - Batch Processing
============================================================
⏰ Started at: 2025-10-07 14:36:00

🔍 Searching for emails with filter: in:inbox
📊 Total emails found: 30
📊 Emails from others: 30

🚀 Starting to process 30 emails...
...
============================================================
📊 Batch Processing Summary
============================================================
✅ Successfully processed: 28/30
❌ Failed: 2/30
⏰ Completed at: 2025-10-07 14:40:22
============================================================

🛑 Stopping MCP server...
✅ MCP server stopped successfully
🎉 Done.
```

---

### 方法 2：手动启动 MCP 服务器

**适用于：单邮件处理、开发调试**

#### 步骤 1：启动 MCP 服务器

```bash
# 终端 1：启动 MCP 服务器（保持运行）
uv run mcp_server

# 或使用完整路径
uv run src/email_auto_responder_flow/tools/mcp_server.py
```

**服务器启动输出：**
```
🔍 Auto-detected free port: 8124
✅ Updated .env: MCP_SERVER_URL=http://127.0.0.1:8124/sse
🚀 Starting Email Tools MCP Server...
📍 Host: 127.0.0.1
🔌 Port: 8124
🔗 SSE Endpoint: http://127.0.0.1:8124/sse
📧 Tools: fetch_new_emails, create_email_draft, get_gmail_thread
INFO:     Uvicorn running on http://127.0.0.1:8124 (Press CTRL+C to quit)
```

**自定义端口：**
```bash
# 指定端口（如果被占用会自动切换到下一个可用端口）
uv run mcp_server --port 9000

# 指定主机和端口
uv run mcp_server --host 0.0.0.0 --port 9000
```

#### 步骤 2：处理单个邮件

```bash
# 终端 2：处理特定邮件
# 确保 MCP 服务器正在运行！

# 处理第一封邮件（索引 0）
uv run src/email_auto_responder_flow/main.py --email-index 0

# 处理第五封邮件（索引 4）
uv run src/email_auto_responder_flow/main.py --email-index 4

# 处理索引为 29 的邮件
uv run src/email_auto_responder_flow/main.py --email-index 29
```

**参数说明：**
- `--email-index` (必需)：要处理的邮件索引（从 0 开始）
  - 索引 0 = 第一封邮件
  - 索引 1 = 第二封邮件
  - 最大索引 = 邮件总数 - 1

**输出结果：**

每次执行会在 `test_results/session_{timestamp}/` 目录下生成 **三个核心文件**：

1. **execution_log.json** - 执行摘要
   ```json
   {
     "timestamp": "2025-10-07T14:34:46",
     "start_time": "2025-10-07T14:34:46",
     "end_time": "2025-10-07T14:35:36",
     "duration_seconds": 50.23,
     "email_index": 0,
     "success": true,
     "error": null,
     "trace_id": "594701a6824813093e427546dbf32fa8"
   }
   ```

2. **inbox_email.json** - 收到的邮件内容
   ```json
   {
     "email_id": "199956fc5a5b122c",
     "thread_id": "199956fc5a5b122c",
     "sender": "someone@example.com",
     "subject": "项目咨询",
     "date": "2025-10-07 14:00:00",
     "snippet": "您好，我对您的服务感兴趣...",
     "email_index": 0
   }
   ```

3. **draft_email.json** - 生成的回复草稿
   ```json
   {
     "email_id": "199956fc5a5b122c",
     "thread_id": "199956fc5a5b122c",
     "recipient": "someone@example.com",
     "subject": "Re: 项目咨询",
     "body": "您好，\n\n感谢您的来信...",
     "response_type": "inquiry_response"
   }
   ```

4. **langfuse_trace.json** (可选) - 完整追踪数据
   - 仅在配置了 Langfuse 时生成
   - 包含完整的 AI 执行轨迹

**重要说明：**
- Gmail API 默认最多返回 10 封邮件，我们已增加到 **100 封**
- 邮件索引从 0 开始（第一封 = 0，第二封 = 1，依此类推）
- 已禁用全邮件模式以确保可靠性
- **必须先启动 MCP 服务器**，否则会报连接错误

---

### 方法 3：Web UI - Streamlit 界面

**需要三个终端：**

```bash
# 终端 1：启动 MCP 服务器
uv run mcp_server

# 终端 2：启动 Flask API 服务器
uv run src/email_auto_responder_flow/api_server.py

# 终端 3：启动 Streamlit UI
uv run streamlit run src/email_auto_responder_flow/app.py
```

然后访问 `http://localhost:8501`，在 Web 界面中：
- 📝 配置邮件处理参数
- 🎯 选择要处理的邮件索引
- 👤 设置用户上下文和回复风格
- ⏱️ 实时监控处理状态
- 📄 查看生成的回复

**示例输出：**
```
============================================================
📧 Email Auto Responder - Batch Processing
============================================================
⏰ Started at: 2025-10-06 10:51:40

🔍 Searching for emails with filter: in:inbox
📊 Total emails found: 30
📊 Emails from others: 30

🚀 Starting to process 30 emails...

------------------------------------------------------------
📬 Processing email 1/30 (index: 0)
------------------------------------------------------------
✅ Email 1 processed successfully

...

============================================================
📊 Batch Processing Summary
============================================================
✅ Successfully processed: 28/30
❌ Failed: 2/30
⏰ Completed at: 2025-10-06 11:15:33
============================================================
```

---

### 方法 4：REST API - Flask 服务

**需要两个终端：**

```bash
# 终端 1：启动 MCP 服务器
uv run mcp_server

# 终端 2：启动 Flask API 服务器
uv run src/email_auto_responder_flow/api_server.py
```

API 服务器运行在 `http://localhost:5000`，提供以下端点：

#### `POST /process_emails`

通过 API 处理特定邮件。

**请求：**
```bash
curl -X POST http://localhost:5000/process_emails \
  -H "Content-Type: application/json" \
  -d '{
    "time_filter": "in:inbox",
    "user_context": "张三，某科技公司的 AI 工程师",
    "response_style": "Professional",
    "auto_create_drafts": true,
    "email_index": 0
  }'
```

**参数：**
- `time_filter`（字符串，默认："in:inbox"）：Gmail 搜索查询
- `user_context`（字符串，**必需**）：用于个性化回复的用户信息
- `response_style`（字符串，默认："Professional"）：回复语气（Professional/Casual/Formal/Friendly）
- `auto_create_drafts`（布尔值，默认：true）：自动创建 Gmail 草稿
- `email_index`（整数，**必需**）：要处理的邮件索引（0 基，>= 0）

**响应：**
```json
{
  "status": "success",
  "result": "...",
  "configuration": {
    "time_filter": "in:inbox",
    "response_style": "Professional",
    "auto_create_drafts": true,
    "email_index": 0
  },
  "duration_seconds": 45.23
}
```

#### `GET /health`

健康检查端点。

```bash
curl http://localhost:5000/health
```

**响应：**
```json
{
  "status": "healthy",
  "service": "Email Auto Responder API"
}
```

---

## 🏗️ MCP 架构说明

### 什么是 MCP？

**MCP (Model Context Protocol)** 是一个标准化协议，用于 AI 应用和工具服务之间的通信。本项目使用 **SSE (Server-Sent Events)** 传输方式。

### 架构优势

- **分离关注点**：工具在独立服务器进程中运行
- **可复用性**：MCP 服务器可被多个应用共享
- **可扩展性**：服务器可分布式部署或容器化
- **热重载**：更新工具无需重启主应用
- **语言无关**：工具可用任何支持 MCP 的语言实现

### 组件说明

**MCP 服务器** (`mcp_server.py`):
- 默认运行在 `http://127.0.0.1:8123/sse`
- 暴露三个工具：`fetch_new_emails`、`create_email_draft`、`get_gmail_thread`
- 使用 FastMCP 框架和 SSE 传输
- 独立进程，必须在主应用前启动（除非使用 test.py）

**MCP 客户端** (在 `crew.py` 中):
- 使用 `MCPServerAdapter` 连接到 MCP 服务器
- 使用上下文管理器管理连接生命周期
- 自动发现服务器提供的工具
- 优雅处理连接错误

### 连接流程

```
主应用 → MCPServerAdapter → HTTP/SSE → MCP 服务器 → Gmail API
```

### 环境变量

```bash
# MCP 服务器 URL（自动更新）
MCP_SERVER_URL="http://127.0.0.1:8124/sse"

# 可选：自定义主机和端口
MCP_HOST=127.0.0.1
MCP_PORT=8124
```

### 故障排除

**问题：无法连接到 MCP 服务器**
- 解决方案：确保 MCP 服务器正在运行（`uv run mcp_server`）
- 检查 `.env` 中的 `MCP_SERVER_URL` 是否正确
- 验证端口未被防火墙阻止

**问题：端口已被占用**
- 解决方案：MCP 服务器会**自动处理**
- 自动查找下一个可用端口（8124、8125 等）
- 自动更新 `.env` 文件
- 无需手动干预！

**问题：工具未被智能体发现**
- 检查 MCP 服务器启动日志是否显示工具注册成功
- 确认 `mcp_adapter.tools` 返回预期的工具列表
- 验证服务器和客户端使用兼容的 MCP 版本

---

## 🤖 AI 智能体与工作流

系统使用两个专门的 AI 智能体：

### 1. 邮件分析智能体
**角色：** 高级邮件分析与分类专家  
**职责：**
- 使用 Gmail API 获取邮件
- 分析邮件内容和上下文
- 分类优先级（高/中/低）
- 判断是否需要回复
- 提取关键信息

### 2. 邮件回复智能体
**角色：** 专业邮件回复专家  
**职责：**
- 生成符合上下文的回复
- 匹配用户的沟通风格
- 创建专业草稿
- 处理各种邮件类型（咨询、请求、通知等）

### 工作流程

```
1. 获取邮件 → 2. 分析与分类 → 3. 生成回复 → 4. 创建草稿
```

每个任务在 `config/tasks.yaml` 中定义，智能体在 `config/agents.yaml` 中配置。

## 📊 Langfuse 追踪

每次执行都会自动追踪以提供可观测性：

### 特性
- **自动插桩**：追踪 CrewAI 和 LiteLLM 调用
- **详细日志**：智能体推理、工具使用、LLM 交互
- **性能指标**：令牌使用、延迟、成本
- **错误追踪**：用于调试的完整堆栈跟踪

### 输出文件

每次执行都会创建一个带时间戳的会话文件夹：

```
test_results/session_20251006_105140/
├── execution_log.json      # 执行摘要
├── inbox_email.json        # 原始邮件
├── draft_email.json        # 生成的回复
└── langfuse_trace.json     # 完整追踪数据
```

**execution_log.json** 示例：
```json
{
  "timestamp": "2025-10-06T10:51:40",
  "start_time": "2025-10-06T10:51:40",
  "end_time": "2025-10-06T10:52:25",
  "duration_seconds": 45.23,
  "email_index": 0,
  "success": true,
  "error": null,
  "trace_id": "abc123..."
}
```

**inbox_email.json** 示例：
```json
{
  "email_id": "18f3a2b1c4d5e6f7",
  "thread_id": "18f3a2b1c4d5e6f7",
  "sender": "client@example.com",
  "subject": "项目咨询",
  "date": "2025-10-06 09:30:00",
  "snippet": "您好，我对您的服务感兴趣...",
  "email_index": 0
}
```

**draft_email.json** 示例：
```json
{
  "email_id": "18f3a2b1c4d5e6f7",
  "thread_id": "18f3a2b1c4d5e6f7",
  "recipient": "client@example.com",
  "subject": "回复：项目咨询",
  "body": "尊敬的客户，\n\n感谢您的来信...",
  "response_type": "inquiry_response"
}
```

## ⚙️ 配置

### 智能体配置（`config/agents.yaml`）

自定义智能体行为、目标和背景故事：

```yaml
email_analyzer:
  role: "高级邮件分析与分类专家"
  goal: "高效分析和分类邮件..."
  backstory: "邮件分类专家..."
```

### 任务配置（`config/tasks.yaml`）

定义任务工作流和预期输出：

```yaml
fetch_emails_task:
  description: "从 Gmail 获取邮件..."
  expected_output: "格式化的邮件数据..."
  agent: email_analyzer
```

## 🔧 故障排除

### Gmail API 问题

**问题：** "Error: Email index 10 out of range. Total emails: 10"  
**解决方案：** 默认的 `max_results` 是 10。我们已将 `email_tool.py` 和 `test.py` 更新为最多获取 100 封邮件。如果你有超过 100 封，可以在代码中增加此值。

**问题：** Gmail API 凭证错误  
**解决方案：** 
1. 确保 `credentials.json` 在项目根目录
2. 删除 `token.json` 并重新授权
3. 检查 Google Cloud Console 中是否已启用 Gmail API

### Langfuse 连接问题

**问题：** 追踪数据未保存  
**解决方案：**
1. 验证 Langfuse 正在运行：`curl http://localhost:3001/api/public/health`
2. 检查 `.env` 中的 `LANGFUSE_HOST`、`LANGFUSE_SECRET_KEY`、`LANGFUSE_PUBLIC_KEY` 是否正确
3. 追踪数据可能需要几秒钟才能传播 - 系统会重试最多 5 次

### API 服务器问题

**问题：** Streamlit 无法连接到 Flask  
**解决方案：** 确保在启动 `app.py` 之前 `api_server.py` 正在运行

## 📚 高级用法

### 自定义邮件过滤器

修改 `time_filter` 参数以使用 Gmail 搜索语法：

```bash
# 来自特定发件人的邮件
--time-filter "from:boss@company.com"

# 仅未读邮件
--time-filter "is:unread"

# 有附件的邮件
--time-filter "has:attachment"

# 组合过滤器
--time-filter "in:inbox is:unread after:2025/10/01"
```

### 扩展系统

1. **添加新工具**：编辑 `tools/email_tool.py`
2. **添加智能体**：编辑 `config/agents.yaml` 和 `crew.py`
3. **修改工作流**：编辑 `config/tasks.yaml`

## 📄 许可证

本项目按原样提供，可用于教育和商业用途。

## 🤝 支持

如有问题或疑问：
- [CrewAI 文档](https://docs.crewai.com)
- [CrewAI GitHub](https://github.com/joaomdmoura/crewai)
- [CrewAI Discord](https://discord.com/invite/X4JWnZnxPb)

---

**基于 CrewAI、OpenAI 和 Gmail API 构建**
