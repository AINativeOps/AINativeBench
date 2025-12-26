# 智能招聘平台（MCP 架构）

基于 CrewAI 多智能体框架和 MCP（Model Context Protocol）协议构建的招聘工作流自动化平台。

## 🎯 概述

本平台使用三个专业化 CrewAI Crew 通过 MCP 协议共享工具，自动化招聘工作流：

- **岗位需求分析** - 分析职位描述并定义评估标准
- **候选人评估** - 多维度打分和排名
- **面试沟通** - 准备面试材料和邮件模板

## 🏗️ 架构

### 架构图

```
┌─────────────────────────────────────┐
│   编排器 (orchestrator.py)          │
│   - 加载测试用例                    │
│   - 协调工作流执行                  │
│   - 管理重试逻辑                    │
│   - 保存结果                        │
└──────────────┬──────────────────────┘
               │ 直接 Python 调用
               ↓
┌──────────────────────────────────────┐
│  三个 CrewAI Crew                    │
│  - 岗位分析 Crew                     │
│  - 候选人评估 Crew                   │
│  - 面试沟通 Crew                     │
└──────────────┬───────────────────────┘
               │ MCP 协议
               ↓
┌──────────────────────────────────────┐
│  MCP 服务器 (mcp_server.py)          │
│  端口: 8150 (自动检测)               │
│  工具: 5 个专业化函数                │
└──────────────────────────────────────┘
```

### 工作流阶段

1. **岗位分析** → 提取需求并定义评估标准
2. **候选人评估** → 根据标准对候选人打分和排名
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

# 终端 2：运行指定测试用例
uv run recruitment_orchestrator case_001
```

## 📁 项目结构

```
intelligent_recruitment_platform-MCP/
├── src/
│   ├── crews/                    # CrewAI Crews
│   │   ├── job_analysis_server/
│   │   │   ├── job_analysis_crew.py  # 岗位分析 crew
│   │   │   └── config/               # 智能体和任务配置
│   │   ├── candidate_evaluation_server/
│   │   │   ├── candidate_evaluation_crew.py
│   │   │   └── config/
│   │   └── interview_communication_server/
│   │       ├── interview_communication_crew.py
│   │       └── config/
│   │
│   ├── orchestrator/             # 工作流协调器
│   │   └── orchestrator.py          # 直接 crew 编排
│   │
│   ├── shared/                   # 共享模块
│   │   └── types.py                 # Pydantic 模型
│   │
│   └── tools/                    # MCP 工具
│       └── mcp_server.py            # MCP 工具服务器（5个工具）
│
├── test_cases/                   # 测试用例
│   ├── case_001/
│   │   ├── job.json              # 岗位描述
│   │   └── candidates.json       # 候选人信息
│   ├── case_002/
│   ├── case_003/
│   └── case_004/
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

通过 MCP 协议提供共享招聘工具。所有 Crew 连接到此服务器访问工具。

**启动服务器：**
```bash
uv run mcp_server
```

**功能说明：**
- 从 8150 开始查找可用端口
- 自动更新 `.env` 中的 `MCP_SERVER_URL`
- 通过 HTTP/SSE 端点暴露 5 个招聘工具
- 持续运行直到手动停止

**命令选项：**
```bash
uv run mcp_server                  # 启动并自动检测端口
uv run mcp_server --no-update-env  # 启动但不更新 .env
```

**输出示例：**
```
🔍 Found available port: 8150
✅ Updated .env with MCP_SERVER_URL=http://127.0.0.1:8150/sse
🚀 Starting MCP server on 127.0.0.1:8150
📡 MCP endpoint: http://127.0.0.1:8150/sse
🔧 Exposing 5 optimized recruitment tools
```

### 2. 编排器 (`src/orchestrator/orchestrator.py`)

协调三阶段招聘工作流。需要 MCP 服务器运行。

**运行编排器：**
```bash
# 运行指定测试用例
uv run recruitment_orchestrator case_001

# 测试用例必须存在于 test_cases/ 目录
uv run recruitment_orchestrator <测试用例名>
```

**功能说明：**
1. 从 `test_cases/<测试用例名>/` 加载测试用例
   - 读取 `job.json`（岗位描述）
   - 读取 `candidates.json`（候选人池）
2. 执行岗位分析 Crew
   - 分析岗位需求
   - 定义评估标准
3. 执行候选人评估 Crew
   - 评估所有候选人
   - 生成排名
4. 执行面试沟通 Crew
   - 创建面试材料
   - 生成邮件模板
5. 保存结果到 `test_results/run_YYYYMMDD_HHMMSS/`

**重试机制：**
- Crew 失败时自动重试
- 默认：2 次重试（可通过 `MAX_CREW_RETRIES` 配置）
- 记录重试次数和最终状态

**输出结构：**
```
test_results/run_YYYYMMDD_HHMMSS/
├── reports/
│   ├── 1_job_requirements_analysis.md
│   ├── 2_candidate_evaluation_report.md
│   ├── 3_interview_materials.md
│   └── recruitment_report.md
├── metadata.json
└── langfuse_trace.json (如果启用 Langfuse)
```

### 3. 自动化测试 (`test.py`)

自动化测试运行器，管理 MCP 服务器并顺序执行测试用例。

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
   - 杀死占用 8150 端口的进程
   - 确保干净启动

3. **服务管理**
   - 自动启动 MCP 服务器
   - 等待 24 秒服务器初始化
   - 每 15 个测试重启服务器（防止内存问题）

4. **测试执行**
   - 发现 `test_cases/` 目录中的所有测试用例
   - 通过编排器执行每个用例
   - 测试间隔 30 秒
   - 跟踪成功/失败状态

5. **清理**
   - 所有测试后停止 MCP 服务器
   - 显示测试摘要

**日志输出**（使用 `--log` 标志时）：
```
logs/test_run_YYYYMMDD_HHMMSS/
├── mcp_server.log                     # MCP 服务器输出
└── orchestrator_<用例名>.log          # 每个测试用例输出
```

**测试结果：**
```
test_results/
├── run_20240101_120000/
├── run_20240101_120530/
└── run_20240101_121100/
```


## 📊 测试用例

测试用例位于 `test_cases/` 目录。

**结构：**
```
test_cases/
└── case_001/
    ├── job.json          # 岗位描述和要求
    └── candidates.json   # 候选人池数据
```

**可用测试用例：**
- `case_001`, `case_002`, `case_003`, `case_004` 等

**创建新测试用例：**
1. 创建目录：`test_cases/case_name/`
2. 添加 `job.json` 包含岗位详情
3. 添加 `candidates.json` 包含候选人数据
4. 运行：`uv run recruitment_orchestrator case_name`

## 🛠️ MCP 工具

MCP 服务器 (`mcp_server.py`) 提供 5 个专业化招聘工具：

| 工具 | 用途 |
|------|---------|
| `unified_web_search` | 市场调研和职位数据 |
| `candidate_profile_analyzer` | 档案分析和岗位匹配评分 |
| `candidate_evaluator_pro` | 综合评估、打分和排名 |
| `comprehensive_interview_material_generator` | 面试问题生成 |
| `email_template_generator` | 邮件模板生成 |

### 工具详情

**1. unified_web_search**
- 使用 Bocha API 执行网络搜索
- 支持：general、candidates、market_research
- 返回格式化结果和摘要

**2. candidate_profile_analyzer**
- 分析候选人档案
- 提取：姓名、邮箱、技术技能、经验
- 计算岗位匹配度评分

**3. candidate_evaluator_pro**
- 多维度评估
- 评分：技术能力（40%）、经验（30%）、文化匹配（30%）
- 自动排名和等级分配（A/B/C/D）
- 生成综合报告

**4. comprehensive_interview_material_generator**
- 生成阶段特定问题
- 阶段：screening、technical、behavioral、final
- 提供评估标准

**5. email_template_generator**
- 创建专业邮件模板
- 类型：outreach、interview_invite、offer、rejection、follow_up
- 使用候选人/岗位详情个性化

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
TEMPERATURE=0.7
TOP_P=0.3

# MCP 服务器（由 mcp_server.py 自动配置）
MCP_SERVER_URL=http://127.0.0.1:8150/sse

# 可选：网络搜索（用于 unified_web_search 工具）
BOCHA_API_KEY=your_bocha_key_here

# 可选：Langfuse 追踪
LANGFUSE_SECRET_KEY=
LANGFUSE_PUBLIC_KEY=
LANGFUSE_HOST=http://localhost:3001

# 可选：重试配置
MAX_CREW_RETRIES=2
```

### MCP 服务器端口

| 服务 | 默认端口 | 自动检测 |
|---------|-------------|-------------|
| MCP 服务器 | 8150 | 是 |

**注意**：MCP 服务器自动检测端口冲突并使用下一个可用端口。

## 🔍 故障排除

### MCP 服务器问题

```bash
# 检查 MCP 服务器是否运行
lsof -i :8150

# 验证 .env 中的 MCP_SERVER_URL
grep MCP_SERVER_URL .env

# 杀死现有 MCP 服务器
pkill -f mcp_server
```

### API 问题

- 验证 `OPENAI_API_KEY` 是否正确设置
- 检查 API 密钥有效性和配额
- 确保在执行编排器之前 MCP 服务器正在运行
- 网络搜索：验证 `BOCHA_API_KEY` 是否设置

### 常见问题

**"MCP Server connection failed"**
- 确保 MCP 服务器已启动：`uv run mcp_server`
- 检查端口可用性：`lsof -i :8150`

**"No test cases found"**
- 验证测试用例目录是否存在：`test_cases/case_name/`
- 确保 `job.json` 和 `candidates.json` 都存在

**"Tool execution failed"**
- 检查 MCP 服务器日志中的错误
- 验证所有必需的 API 密钥已在 `.env` 中设置

## 📋 功能特性

- **MCP 架构** - 集中化工具服务器，所有 Crew 可访问
- **直接 Crew 执行** - 基于 Python 的协调，无 HTTP 开销
- **5 个专业化工具** - 网络搜索、档案分析、评估、面试准备、邮件模板
- **自动化测试** - 批量执行，自动服务器管理
- **结构化报告** - 每个工作流阶段的 Markdown 报告
- **重试机制** - Crew 失败时自动重试
- **分布式追踪** - 可选的 Langfuse 集成用于可观测性

## 📝 开发指南

### 添加新的 Crew

1. 创建 crew 目录：
   ```bash
   mkdir -p src/crews/new_crew_name/config
   ```

2. 在 `src/crews/new_crew_name/new_crew_name_crew.py` 创建 crew 类：
   ```python
   from crewai import Agent, Crew, Task
   from crewai.project import CrewBase, agent, crew, task
   from crewai_tools import MCPTool
   
   @CrewBase
   class NewCrewNameCrew:
       @agent
       def specialist_agent(self) -> Agent:
           # 定义智能体
           pass
       
       @task
       def specialist_task(self) -> Task:
           # 定义任务
           pass
       
       @crew
       def crew(self) -> Crew:
           return Crew(agents=[...], tasks=[...])
   ```

3. 创建配置文件：
   - `config/agents.yaml` - 智能体定义
   - `config/tasks.yaml` - 任务定义

4. 在 `src/orchestrator/orchestrator.py` 更新编排器：
   - 导入新的 crew 类
   - 添加执行方法
   - 集成到工作流

### 添加 MCP 工具

编辑 `src/tools/mcp_server.py`：

```python
@mcp.tool()
async def your_new_tool(param1: str, param2: int) -> str:
    """
    LLM 使用的工具描述。
    
    Parameters:
    - param1: 描述
    - param2: 描述
    
    Returns:
    - 结果描述
    """
    # 实现
    return result
```

重启 MCP 服务器以加载新工具。

### 扩展编排器

1. 在 `_run_workflow()` 方法中添加新的工作流步骤
2. 在 `save_results()` 方法中保存额外报告
3. 如需要更新元数据结构

## 📚 相关资源

- [CrewAI 文档](https://docs.crewai.com) - 多智能体框架
- [MCP 协议](https://modelcontextprotocol.io) - 工具服务器协议
- [Langfuse](https://langfuse.com) - LLM 追踪和可观测性

## 🤝 贡献

1. 维护 MCP 架构和基于 crew 的设计
2. 遵循现有代码模式
3. 更新测试和文档
4. 提交前使用 `python test.py` 测试

## 📄 许可证

MIT License

## 🆘 支持

遇到问题或有疑问：
- 检查 `test_results/` 和 `logs/` 目录中的日志
- 验证 MCP 服务器正在运行
- 确保环境变量在 `.env` 中正确设置
- 检查 MCP 服务器连接性

---

**架构**：基于 MCP 的 CrewAI  
**版本**：2.0.0
