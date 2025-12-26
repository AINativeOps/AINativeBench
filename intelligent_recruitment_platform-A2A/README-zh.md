# 智能招聘平台（A2A 架构）

基于 CrewAI 多智能体架构和 A2A（Agent-to-Agent）协议构建的招聘工作流自动化平台。

## 🎯 概述

本平台使用三个专业化 A2A 智能体服务器通过 HTTP 和 A2A 协议异步通信，自动化招聘工作流：

- **岗位需求分析** - 分析职位描述并定义评估标准
- **候选人评估** - 多维度打分和排名
- **面试沟通** - 准备面试材料和邮件模板

## 🏗️ 架构

### 架构图

```
┌─────────────────────────────────────────┐
│   编排器 (orchestrator.py)              │
│   - HTTP 客户端                         │
│   - A2A JSONRPC 2.0 协议                │
│   - 协调工作流                          │
└────────────┬────────────────────────────┘
             │ HTTP + A2A 协议
             ↓
┌─────────────────────────────────────────┐
│  三个 A2A 智能体服务器                  │
│  - 岗位分析 (端口 10001)                │
│  - 候选人评估 (端口 10002)              │
│  - 面试沟通 (端口 10003)                │
└────────────┬────────────────────────────┘
             │ MCP 协议
             ↓
┌─────────────────────────────────────────┐
│  MCP 服务器 (端口 8123)                 │
│  - 8 个招聘工具                         │
│  - 所有 A2A 服务器共享                  │
└─────────────────────────────────────────┘
```

### 工作流阶段

1. **岗位分析** → 提取需求并定义评估标准
2. **候选人评估** → 异步对候选人打分和排名
3. **面试沟通** → 生成面试问题和邮件模板

## 🚀 快速开始

### 前置要求

```bash
# 安装 uv（推荐）
curl -LsSf https://astral.sh/uv/install.sh | sh

# 安装依赖
uv sync
```

### 配置环境

```bash
# 复制示例环境文件
cp .env.example .env

# 编辑 .env 并设置你的 API 密钥
# 必需：OPENAI_API_KEY
# 可选：BOCHA_API_KEY（用于网络搜索）
```

### 运行完整工作流

**方式1：自动化测试（推荐）**
```bash
# 运行所有测试用例并记录日志
python test.py --log

# 不记录日志（输出到控制台）
python test.py
```

**方式2：手动执行**
```bash
# 终端 1：启动 MCP 服务器
uv run mcp_server

# 终端 2：启动岗位分析服务器
uv run job_analysis_server

# 终端 3：启动候选人评估服务器
uv run candidate_evaluation_server

# 终端 4：启动面试沟通服务器
uv run interview_communication_server

# 终端 5：运行编排器
uv run recruitment_orchestrator case_fullstack_001
```

## 📁 项目结构

```
intelligent_recruitment_platform-A2A/
├── src/
│   ├── a2a_servers/              # A2A 微服务
│   │   ├── job_analysis_server/  # 岗位分析服务
│   │   │   ├── __main__.py           # 服务器启动（第1层）
│   │   │   ├── agent_executor.py     # A2A 协议桥接（第2层）
│   │   │   ├── agent.py              # 智能体包装器（第3层）
│   │   │   ├── job_analysis_crew.py  # CrewAI Crew
│   │   │   └── config/               # 智能体和任务配置
│   │   ├── candidate_evaluation_server/  # 候选人评估服务
│   │   └── interview_communication_server/  # 面试沟通服务
│   │
│   ├── orchestrator/             # 工作流协调器
│   │   └── orchestrator.py          # 异步 A2A 编排
│   │
│   ├── shared/                   # 共享模块
│   │   ├── types.py                 # Pydantic 模型
│   │   └── server_config.py         # 端口管理
│   │
│   └── tools/                    # MCP 工具
│       └── mcp_server.py            # 8 个招聘工具
│
├── test_cases/                   # 测试用例
│   ├── case_fullstack_001/
│   │   ├── job.json              # 岗位描述
│   │   └── candidates.json       # 候选人信息
│   ├── case_frontend_002/
│   └── case_backend_003/
│
├── test_results/                 # 输出目录
│   └── run_YYYYMMDD_HHMMSS/
│       ├── reports/
│       │   ├── 1_job_requirements_analysis.md
│       │   ├── 2_candidate_evaluation_report.md
│       │   ├── 3_interview_materials.md
│       │   └── recruitment_report.md
│       └── metadata.json
│
├── test.py                       # 自动化测试脚本
├── pyproject.toml               # 项目配置
└── .env                         # 环境变量
```

## 🔧 核心组件

### 1. MCP 服务器 (`src/tools/mcp_server.py`)

通过 MCP 协议为所有 A2A 智能体服务器提供 8 个共享招聘工具。

**启动服务器：**
```bash
uv run mcp_server
```

**功能说明：**
- 从 8123 开始查找可用端口
- 自动更新 `.env` 中的 `MCP_SERVER_URL`
- 通过 HTTP/SSE 端点暴露 8 个招聘工具
- 持续运行直到手动停止

**命令选项：**
```bash
uv run mcp_server                  # 启动并自动检测端口
uv run mcp_server --port 8200      # 使用自定义端口
uv run mcp_server --host 0.0.0.0   # 绑定到所有接口
uv run mcp_server --no-update-env  # 不更新 .env 文件
```

### 2. A2A 智能体服务器

三个独立的 HTTP 服务器，通过 A2A 协议暴露 CrewAI crew。

**启动单个服务器：**
```bash
# 岗位分析服务器（端口 10001）
uv run job_analysis_server

# 候选人评估服务器（端口 10002）
uv run candidate_evaluation_server

# 面试沟通服务器（端口 10003）
uv run interview_communication_server
```

**每个服务器的功能：**
- 暴露符合 A2A 标准的 HTTP 端点
- 在 `/.well-known/agent-card.json` 提供 Agent Card
- 接受通过 A2A 协议的 JSONRPC 2.0 请求
- 执行 CrewAI crew 并返回结果
- 连接到 MCP 服务器访问工具

**命令选项：**
```bash
--host TEXT      # 主机地址（默认：localhost）
--port INTEGER   # 端口号（默认：自动检测）
--no-update-env  # 不更新 .env 文件
```

### 3. 编排器 (`src/orchestrator/orchestrator.py`)

通过 HTTP 调用 A2A 服务器来协调工作流。

**运行编排器：**
```bash
# 运行指定测试用例
uv run recruitment_orchestrator case_fullstack_001

# 测试用例必须存在于 test_cases/ 目录
uv run recruitment_orchestrator <测试用例名>
```

**功能说明：**
1. 从 `test_cases/<测试用例名>/` 加载测试用例
   - 读取 `job.json`（岗位描述）
   - 读取 `candidates.json`（候选人池）
2. 通过 HTTP + A2A 协议调用岗位分析服务器
   - 发送 JSONRPC 2.0 请求
   - 等待分析结果
3. 调用候选人评估服务器
   - 评估所有候选人
   - 接收排名结果
4. 调用面试沟通服务器
   - 生成面试材料
   - 创建邮件模板
5. 保存结果到 `test_results/run_YYYYMMDD_HHMMSS/`

**前提条件：**
- MCP 服务器必须运行
- 所有 3 个 A2A 服务器必须运行
- `test_cases/` 目录中存在有效测试用例

**重试机制：**
- Crew 失败时自动重试
- 默认：2 次重试（可通过 `MAX_CREW_RETRIES` 配置）

### 4. 自动化测试 (`test.py`)

自动化测试运行器，管理所有服务器并顺序执行测试用例。

**用法：**
```bash
# 运行所有测试用例并记录日志
python test.py --log

# 不记录日志（更快，占用更少磁盘空间）
python test.py
```

**功能说明：**
1. **环境验证**
   - 检查 `OPENAI_API_KEY` 是否设置
   - 验证 `.env` 配置

2. **端口清理**
   - 杀死占用端口 8123, 10001-10003 的进程
   - 确保干净启动

3. **服务管理**
   - 启动 MCP 服务器
   - 等待 24 秒 MCP 初始化
   - 启动 3 个 A2A 服务器
   - 等待 30 秒 A2A 服务器初始化

4. **测试执行**
   - 发现 `test_cases/` 目录中的所有测试用例
   - 通过编排器执行每个用例
   - 测试间隔 30 秒
   - 跟踪成功/失败状态

5. **清理**
   - 所有测试后停止所有服务器
   - 显示测试摘要

**日志输出**（使用 `--log` 标志时）：
```
logs/test_run_YYYYMMDD_HHMMSS/
├── mcp_server.log                      # MCP 服务器输出
├── job_analysis_server.log             # 岗位分析服务器输出
├── candidate_evaluation_server.log     # 候选人评估服务器输出
├── interview_communication_server.log  # 面试沟通服务器输出
└── orchestrator_<测试用例名>.log       # 每个测试用例输出
```

**测试结果：**
```
test_results/
├── run_20240101_120000/
├── run_20240101_120530/
└── run_20240101_121100/
```


## 📊 测试用例

测试用例位于 `test_cases/` 目录。每个测试用例包含：

- **job.json** - 岗位描述和要求
- **candidates.json** - 候选人池数据

### 可用测试用例

- `case_fullstack_001` - 高级全栈开发工程师
- `case_frontend_002` - 前端工程师
- `case_backend_003` - 后端工程师

### 创建新测试用例

1. 创建目录：`test_cases/case_name/`
2. 添加 `job.json` 包含岗位详情
3. 添加 `candidates.json` 包含候选人数据

## 🛠️ MCP 工具

MCP 服务器提供 8 个专业化招聘工具：

| 工具 | 用途 |
|------|---------|
| `unified_web_search` | 网络搜索用于市场调研和职位数据 |
| `candidate_profile_analyzer` | 分析候选人档案并提取关键信息 |
| `multi_dimensional_candidate_evaluator` | 多维度候选人评估 |
| `candidate_scoring_and_ranking_system` | 系统化对候选人打分和排名 |
| `intelligent_job_matching_engine` | 将候选人匹配到岗位需求 |
| `comprehensive_interview_material_generator` | 生成面试问题和框架 |
| `email_template_generator` | 生成专业邮件模板 |
| `personalized_email_communication_system` | 创建个性化候选人沟通 |

## 📈 输出报告

每次工作流执行生成：

1. **1_job_requirements_analysis.md** - 分析的岗位需求和评估标准
2. **2_candidate_evaluation_report.md** - 候选人分数、排名和匹配分析
3. **3_interview_materials.md** - 定制化面试问题和框架
4. **recruitment_report.md** - 综合招聘活动概览
5. **metadata.json** - 执行元数据

**输出目录结构：**

```
test_results/run_YYYYMMDD_HHMMSS/
├── reports/
│   ├── 1_job_requirements_analysis.md
│   ├── 2_candidate_evaluation_report.md
│   ├── 3_interview_materials.md
│   └── recruitment_report.md
└── metadata.json
```

## ⚙️ 配置

### 环境变量

```bash
# OpenAI 配置（必需）
OPENAI_API_KEY=your_key_here
OPENAI_API_BASE=https://api.openai.com/v1
MODEL_NAME=gpt-4o-mini

# MCP 服务器（自动配置）
MCP_SERVER_URL=http://127.0.0.1:8123/sse

# A2A 服务（自动配置）
JOB_ANALYSIS_SERVER_URL=http://localhost:10001
CANDIDATE_EVALUATION_SERVER_URL=http://localhost:10002
INTERVIEW_COMMUNICATION_SERVER_URL=http://localhost:10003

# 可选：网络搜索
BOCHA_API_KEY=your_bocha_key_here

# 可选：Langfuse 追踪
LANGFUSE_SECRET_KEY=
LANGFUSE_PUBLIC_KEY=
LANGFUSE_HOST=http://localhost:3001
```

### 服务端口

| 服务 | 默认端口 | 环境变量 |
|---------|-------------|---------------------|
| MCP 服务器 | 8123 | `MCP_SERVER_URL` |
| 岗位分析 | 10001 | `JOB_ANALYSIS_SERVER_URL` |
| 候选人评估 | 10002 | `CANDIDATE_EVALUATION_SERVER_URL` |
| 面试沟通 | 10003 | `INTERVIEW_COMMUNICATION_SERVER_URL` |

**注意**：服务器自动检测端口冲突，如果默认端口被占用会使用替代端口。

## 🔍 故障排除

### MCP 服务器问题

```bash
# 检查 MCP 服务器是否运行
lsof -i :8123

# 验证 .env 中的 MCP_SERVER_URL
grep MCP_SERVER_URL .env
```

### 端口冲突

服务器自动查找可用端口。检查日志查看实际使用的端口。

### API 问题

- 验证 `OPENAI_API_KEY` 是否正确设置
- 检查 API 密钥有效性和配额
- 确保在启动 A2A 服务器之前 MCP 服务器正在运行

### 进程清理

```bash
# 检查端口使用情况
lsof -i :8123 -i :10001 -i :10002 -i :10003

# 杀死特定服务
pkill -f mcp_server
pkill -f job_analysis_server
pkill -f candidate_evaluation_server
pkill -f interview_communication_server

# 或使用 test.py（自动清理）
python test.py
```

## 📋 功能特性

- **A2A 微服务架构** - 通过 A2A 协议通信的独立 HTTP 服务
- **异步处理** - 通过 HTTP 请求并发执行
- **MCP 工具集成** - 8 个专业化招聘工具，所有智能体共享
- **自动化服务管理** - 批量执行，自动启动/停止服务器
- **结构化报告** - 每个工作流阶段的 Markdown 报告
- **重试机制** - Crew 失败时自动重试
- **分布式追踪** - 可选的 OpenTelemetry + Langfuse 集成用于可观测性

## 📝 开发指南

### 添加新的 A2A 服务

1. 创建服务目录：
   ```bash
   mkdir -p src/a2a_servers/new_service/config
   ```

2. 实现三层架构：
   
   **第1层：服务器入口点 (`__main__.py`)**
   ```python
   from a2a.server.apps import A2AStarletteApplication
   from a2a.types import AgentCard
   
   def main():
       agent_card = AgentCard(name="新服务智能体", ...)
       request_handler = DefaultRequestHandler(agent_executor=NewExecutor())
       server = A2AStarletteApplication(agent_card, request_handler)
       app = server.build()
       uvicorn.run(app, host=host, port=port)
   ```
   
   **第2层：A2A 协议桥接 (`agent_executor.py`)**
   ```python
   from a2a.server.agent_executors import BaseAgentExecutor
   
   class NewExecutor(BaseAgentExecutor):
       async def execute(self, request):
           # 提取数据，调用智能体，返回结果
           pass
   ```
   
   **第3层：智能体包装器 (`agent.py`)**
   ```python
   class NewAgent:
       def execute(self, inputs):
           # 执行 CrewAI crew
           return result
   ```

3. 创建 crew 定义 (`new_service_crew.py`) 和配置文件

4. 更新 `pyproject.toml`：
   ```toml
   [project.scripts]
   new_service_server = "a2a_servers.new_service.__main__:main"
   ```

5. 更新 `test.py` 中的 SERVICES 配置

### 扩展编排器

修改 `src/orchestrator/orchestrator.py`：
1. 在 `_run_workflow()` 方法中添加新的 A2A 服务器调用
2. 使用新服务器 URL 更新 `_call_a2a_server()`
3. 在 `save_results()` 方法中保存额外报告

## 📚 相关资源

- [CrewAI 文档](https://docs.crewai.com) - 多智能体框架
- [A2A SDK 文档](https://github.com/google/a2a) - Agent-to-Agent 协议
- [MCP 协议](https://modelcontextprotocol.io) - 工具服务器协议
- [Langfuse](https://langfuse.com) - LLM 追踪和可观测性

## 📄 许可证

MIT License

## 🆘 支持

遇到问题或有疑问：
- 检查 `test_results/` 和 `logs/` 目录中的日志
- 验证所有服务是否正在运行
- 确保环境变量正确设置
- 检查 MCP 服务器连接性

---

**状态**：✅ 生产就绪  
**版本**：1.0.0  
**最后更新**：2025-01-16
