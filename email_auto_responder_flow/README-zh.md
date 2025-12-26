# Email Auto Responder Flow（邮件自动回复系统）

基于 [crewAI](https://crewai.com) 构建的智能邮件处理系统，能够分析收件箱邮件并自动生成专业回复。该多智能体 AI 系统通过协作理解邮件上下文、分类优先级并起草合适的回复。

[English Documentation](./README.md)

## 🌟 特性

- **智能邮件分析**：自动按优先级和类型分类邮件
- **智能回复生成**：创建符合上下文的专业邮件草稿
- **Gmail 集成**：与 Gmail API 无缝连接，读取和起草邮件
- **多种接口**：命令行、Web UI（Streamlit）和 REST API
- **批量处理**：单个命令顺序处理多封邮件
- **高级追踪**：Langfuse 集成提供完整的可观测性
- **灵活配置**：基于 YAML 的智能体和任务配置

## 📁 项目结构

```
email_auto_responder_flow/
├── src/email_auto_responder_flow/
│   ├── main.py              # CLI 入口点，处理单个邮件
│   ├── api_server.py        # Flask REST API 服务器
│   ├── app.py               # Streamlit Web 界面
│   ├── crew.py              # CrewAI 智能体定义和工作流
│   ├── config/
│   │   ├── agents.yaml      # 智能体配置
│   │   └── tasks.yaml       # 任务定义
│   └── tools/
│       └── email_tool.py    # Gmail API 工具
├── test.py                  # 批量处理脚本
├── credentials.json         # Gmail API 凭证（需要自己提供）
├── token.json              # Gmail API 令牌（自动生成）
├── .env                    # 环境变量
└── test_results/           # 执行日志和追踪数据
```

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

### 方法 1：命令行 - 处理单个邮件（`main.py`）

通过索引处理特定邮件：

```bash
# 处理第一封邮件（索引 0）
uv run src/email_auto_responder_flow/main.py --email-index 0

# 处理第五封邮件（索引 4）
uv run src/email_auto_responder_flow/main.py --email-index 4

# 处理索引为 29 的邮件
uv run src/email_auto_responder_flow/main.py --email-index 29
```

**参数：**
- `--email-index`（必需）：要处理的邮件的 0 基索引

**输出：**
- 创建 `test_results/session_{timestamp}/` 目录，包含：
  - `execution_log.json` - 执行元数据、trace ID、持续时间、状态
  - `inbox_email.json` - 原始邮件内容
  - `draft_email.json` - 生成的回复草稿
  - `langfuse_trace.json` - 完整追踪数据（如果配置了 Langfuse）

**重要说明：**
- Gmail API 默认最多返回 10 封邮件。我们已在代码中将此值增加到 **100**
- 邮件索引从 0 开始（第一封邮件 = 0，第二封 = 1，以此类推）
- 为了可靠性，已禁用全邮件模式

### 方法 2：批量处理（`test.py`）

顺序处理收件箱中的所有邮件：

```bash
uv run test.py
```

**功能说明：**
1. 查询 Gmail API 获取邮件总数（最多 100 封）
2. 遍历每个邮件索引（0, 1, 2, ...）
3. 分别用每个索引调用 `main.py`
4. 为每封邮件创建独立的 `session_{timestamp}` 文件夹
5. 提供成功和失败的汇总信息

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

### 方法 3：REST API（`api_server.py`）

启动 Flask API 服务器：

```bash
uv run src/email_auto_responder_flow/api_server.py
```

服务器运行在 `http://localhost:5000`，提供以下端点：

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

### 方法 4：Web UI（`app.py`）

启动 Streamlit Web 界面：

```bash
# 首先，在一个终端启动 API 服务器
uv run src/email_auto_responder_flow/api_server.py

# 然后，在另一个终端启动 Streamlit 应用
uv run streamlit run src/email_auto_responder_flow/app.py
```

Web UI 将在 `http://localhost:8501` 打开，提供交互式界面：
- 配置邮件处理参数
- 选择要处理的邮件索引
- 设置用户上下文和回复风格
- 实时监控处理状态
- 查看生成的回复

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
