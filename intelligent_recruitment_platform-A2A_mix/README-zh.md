# 智能招聘平台（多框架 A2A 架构）

使用**多个 AI 框架**（LangGraph、CrewAI、AutoGen）构建的招聘工作流自动化平台，通过 A2A（Agent-to-Agent）协议实现跨框架通信。

## 🎯 概述

本平台展示了**多框架集成**，使用三个不同的 AI 智能体框架通过 A2A 协议异步通信：

- **岗位需求分析** (LangGraph) - 基于图的推理用于岗位分析
- **候选人评估** (CrewAI) - 多智能体协作评估
- **面试沟通** (AutoGen) - 对话式 AI 生成面试材料

## 🏗️ 架构

### 多框架架构

```
┌─────────────────────────────────────────┐
│   编排器 (orchestrator.py)              │
│   - HTTP 客户端                         │
│   - A2A JSONRPC 2.0 协议                │
│   - 框架无关的协调                      │
└────────────┬────────────────────────────┘
             │ HTTP + A2A 协议
             ↓
┌─────────────────────────────────────────┐
│  三个 A2A 服务器（不同框架）             │
│  ┌─────────────────────────────────┐   │
│  │ 岗位分析（端口 10001）          │   │
│  │ 框架：LangGraph                 │   │
│  └─────────────────────────────────┘   │
│  ┌─────────────────────────────────┐   │
│  │ 候选人评估（端口 10002）        │   │
│  │ 框架：CrewAI                    │   │
│  └─────────────────────────────────┘   │
│  ┌─────────────────────────────────┐   │
│  │ 面试沟通（端口 10003）          │   │
│  │ 框架：AutoGen                   │   │
│  └─────────────────────────────────┘   │
└────────────┬────────────────────────────┘
             │ MCP 协议
             ↓
┌─────────────────────────────────────────┐
│  MCP 服务器（端口 8123）                 │
│  - 8 个招聘工具                         │
│  - 所有框架共享                         │
└─────────────────────────────────────────┘
```

### 工作流阶段

1. **岗位分析 (LangGraph)** → 基于图的工作流进行需求提取
2. **候选人评估 (CrewAI)** → 多智能体协作打分和排名
3. **面试沟通 (AutoGen)** → 对话式生成面试材料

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

```bash
# 方式1：自动启动所有服务
python test.py --log

# 方式2：手动启动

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

## 目录

- [项目结构](#项目结构)
- [可用命令](#可用命令)
- [测试用例](#测试用例)
- [MCP 工具](#mcp-工具)
- [输出报告](#输出报告)
- [配置](#配置)
- [故障排除](#故障排除)
- [功能特性](#功能特性)

## 📁 项目结构

```
intelligent_recruitment_platform-A2A_mix/
├── src/
│   ├── a2a_servers/              # A2A 服务器（多框架）
│   │   ├── job_analysis_server/  # 基于 LangGraph 的服务器
│   │   │   ├── __main__.py           # 服务器启动（第1层）
│   │   │   ├── agent_executor.py     # A2A 协议桥接（第2层）
│   │   │   ├── agent.py              # LangGraph 智能体包装器（第3层）
│   │   │   └── workflow.py           # LangGraph 工作流定义
│   │   ├── candidate_evaluation_server/  # 基于 CrewAI 的服务器
│   │   │   ├── __main__.py
│   │   │   ├── agent_executor.py
│   │   │   ├── agent.py              # CrewAI 智能体包装器
│   │   │   ├── candidate_evaluation_crew.py  # CrewAI Crew
│   │   │   └── config/               # 智能体和任务配置
│   │   └── interview_communication_server/  # 基于 AutoGen 的服务器
│   │       ├── __main__.py
│   │       ├── agent_executor.py
│   │       ├── agent.py              # AutoGen 智能体包装器
│   │       └── agents/               # AutoGen 智能体配置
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

## 🔧 可用命令

### 服务管理

```bash
# 启动单个服务
uv run mcp_server
uv run job_analysis_server
uv run candidate_evaluation_server
uv run interview_communication_server

# 为测试用例运行编排器
uv run recruitment_orchestrator case_fullstack_001
```

### test.py - 自动化测试脚本

`test.py` 是运行和测试系统的主要工具。

**功能：**
- **自动化服务管理** - 启动和停止所有4个服务器
- **环境清理** - 清除可能冲突的残留进程
- **端口检测** - 自动检测并清理端口占用
- **测试执行** - 顺序运行所有测试用例
- **日志管理** - 可选地保存所有服务器输出到文件
- **结果报告** - 显示测试通过/失败统计

**基本用法：**

```bash
# 运行所有测试用例（不保存日志）
python test.py

# 运行所有测试用例并保存日志到 logs/ 目录
python test.py --log
# 或使用简写
python test.py -l
```

**test.py 执行流程：**
1. 检查 `.env` 配置
2. 清理端口上的残留进程
3. 启动 MCP 服务器（端口 8123）
4. 启动 3 个 A2A 服务器（端口 10001-10003）
5. 等待所有服务准备就绪
6. 顺序执行每个测试用例
7. 生成招聘报告到 `test_results/` 目录
8. 显示测试结果摘要
9. 优雅地停止所有服务器

**日志输出位置：**（当使用 `--log` 选项时）
```
logs/test_run_YYYYMMDD_HHMMSS/
├── mcp_server.log                    # MCP 工具服务器日志
├── job_analysis_server.log           # 岗位分析服务日志
├── candidate_evaluation_server.log   # 候选人评估服务日志
├── interview_communication_server.log # 面试沟通服务日志
└── orchestrator_<测试用例名>.log     # 每个测试用例的编排器日志
```

### mcp_server.py - MCP 工具服务器

MCP 服务器为所有 A2A 智能体提供共享的招聘工具。

**启动方式：**

```bash
# 自动检测端口（默认从 8123 开始）
uv run mcp_server

# 指定自定义端口
uv run mcp_server --port 8200

# 指定主机地址
uv run mcp_server --host 0.0.0.0

# 禁止更新 .env 文件
uv run mcp_server --no-update-env
```

**提供的工具：**
1. `unified_web_search` - 统一网络搜索工具
2. `candidate_profile_analyzer` - 候选人档案分析器
3. `multi_dimensional_candidate_evaluator` - 多维度候选人评估器
4. `candidate_scoring_and_ranking_system` - 候选人评分排名系统
5. `intelligent_job_matching_engine` - 智能岗位匹配引擎
6. `comprehensive_interview_material_generator` - 综合面试材料生成器
7. `email_template_generator` - 邮件模板生成器
8. `personalized_email_communication_system` - 个性化邮件沟通系统

**自动配置：**
- 自动检测可用端口
- 自动更新 `.env` 文件中的 `MCP_SERVER_URL`
- 所有 A2A 服务器自动连接到此 URL

### 单独运行 A2A 服务器

适用于开发和调试：

```bash
# 启动岗位分析服务器
uv run job_analysis_server
# 默认端口：10001
# 环境变量：JOB_ANALYSIS_SERVER_URL

# 启动候选人评估服务器
uv run candidate_evaluation_server
# 默认端口：10002
# 环境变量：CANDIDATE_EVALUATION_SERVER_URL

# 启动面试沟通服务器
uv run interview_communication_server
# 默认端口：10003
# 环境变量：INTERVIEW_COMMUNICATION_SERVER_URL
```

**服务器选项：**
```bash
# 所有服务器支持相同选项
--host TEXT      # 主机地址（默认：localhost）
--port INTEGER   # 端口号（默认：自动检测）
--no-update-env  # 不更新 .env 文件
```

### 运行编排器

编排器协调整个招聘工作流：

```bash
# 使用测试用例名称运行
uv run recruitment_orchestrator case_fullstack_001

# 可用的测试用例：
# - case_fullstack_001  （全栈开发工程师）
# - case_frontend_002   （前端工程师）
# - case_backend_003    （后端工程师）
```

**前提条件：**
- MCP 服务器必须运行
- 所有 3 个 A2A 服务器必须运行
- 测试用例必须存在于 `test_cases/` 目录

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

平台提供 8 个专业化招聘工具：

| 工具 | 用途 |
|------|---------|
| `unified_web_search` | 市场调研和职位数据 |
| `candidate_profile_analyzer` | 候选人档案分析 |
| `multi_dimensional_candidate_evaluator` | 多维度评估 |
| `candidate_scoring_and_ranking_system` | 系统化排名 |
| `intelligent_job_matching_engine` | 职位匹配 |
| `comprehensive_interview_material_generator` | 面试材料 |
| `email_template_generator` | 邮件模板生成 |
| `personalized_email_communication_system` | 个性化沟通 |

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

- **多框架集成** - LangGraph、CrewAI 和 AutoGen 通过 A2A 协议协同工作
- **框架无关通信** - A2A 协议实现无缝跨框架消息传递
- **基于图的推理** - LangGraph 用于结构化岗位分析工作流
- **多智能体协作** - CrewAI 用于协作式候选人评估
- **对话式 AI** - AutoGen 用于动态生成面试材料
- **MCP 工具共享** - 8 个招聘工具所有框架可访问
- **自动化服务管理** - 批量执行，自动启动/停止服务器
- **结构化报告** - 每个工作流阶段的 Markdown 报告
- **分布式追踪** - 可选的 OpenTelemetry + Langfuse 集成用于可观测性

## 📝 开发指南

### 添加新的 A2A 服务

1. **选择你的框架** - LangGraph、CrewAI、AutoGen 或其他
2. **创建服务目录：**
   ```bash
   mkdir -p src/a2a_servers/new_service
   ```

3. **实现三层架构：**
   
   **第1层：服务器入口点 (`__main__.py`)**
   - 框架无关的 A2A 服务器设置
   - 使用 A2A SDK 创建 HTTP 服务器
   
   **第2层：A2A 协议桥接 (`agent_executor.py`)**
   - 将 A2A 请求转换为框架调用
   - 将框架响应转换为 A2A 格式
   
   **第3层：框架特定智能体 (`agent.py`)**
   - LangGraph：定义图工作流
   - CrewAI：定义 crew 和 agents
   - AutoGen：定义 assistant 配置

4. **在 `pyproject.toml` 更新依赖：**
   ```toml
   dependencies = [
       "your-framework>=version",
   ]
   ```

5. **在 `test.py` 更新服务配置**

### 框架特定示例

**LangGraph 服务：**
```python
# agent.py
from langgraph.graph import StateGraph

graph = StateGraph(...)
graph.add_node("analyze", analyze_node)
graph.compile()
```

**CrewAI 服务：**
```python
# agent.py
from crewai import Agent, Task, Crew

crew = Crew(agents=[...], tasks=[...])
result = crew.kickoff()
```

**AutoGen 服务：**
```python
# agent.py
from autogen_agentchat.agents import AssistantAgent

agent = AssistantAgent(name="...", model_client=...)
result = await agent.run(task=...)
```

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
