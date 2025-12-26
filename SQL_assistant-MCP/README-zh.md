# SQL 助手团队 (SQL Assistant Crew)

基于 CrewAI 和 MCP (Model Context Protocol) 架构的多智能体 SQL 助手。

## 项目概述

本项目使用 CrewAI 框架和 MCP 架构实现智能 SQL 助手。通过多智能体协作，包括查询生成、代码审查、合规检查和结果解释，将自然语言查询转换为 SQL 语句。

## 架构设计

**基于 MCP 的设计**：项目使用 Model Context Protocol (MCP) 通过服务器-客户端架构暴露数据库工具：
- **MCP 服务器**：通过 SSE 传输提供数据库操作（架构检索、查询执行、验证）
- **主应用程序**：通过 `MCPServerAdapter` 消费 MCP 工具
- **跨进程通信**：通过环境变量和 `.env` 文件同步数据库路径

### 工具过滤机制

系统采用基于 CrewAI 的多智能体架构，配备**工具过滤机制**以优化性能：

#### 工具过滤

每个agent只能访问其需要的工具，减少token使用并提高专注度：

| Agent | 允许的工具 | 用途 |
|-------|-----------|------|
| **SQL生成器** | `get_database_schema`, `get_table_sample`, `get_column_stats` | Schema探索和数据采样 |
| **SQL审查员** | `validate_sql_syntax`, `get_database_schema` | 语法验证和Schema确认 |
| **合规检查员** | 无 | 基于策略的合规检查 |
| **结果解释员** | 无 | 解释已提供的结果 |

此方法的优势：

- **减少token消耗** - 限制提示词中的工具描述
- **提高agent专注度** - 防止工具混淆
- **增强安全性** - 按角色限制工具访问
- **加速执行** - 减少需要考虑的工具

## 核心功能

- **自然语言转 SQL**：将用户问题转换为 SQL 查询
- **多智能体协作**：查询生成器、代码审查员、合规检查员、结果解释器协同工作
- **MCP 架构**：通过 Model Context Protocol 实现可扩展的工具分发
- **单进程**：所有 crews 在同一进程中运行，通过直接调用通信
- **安全与合规**：验证查询的数据隐私和治理合规性
- **自动化测试**：完整的测试框架与自动 MCP 服务器管理
- **结果解释**：提供业务友好的查询结果分析
- **可观测性**：集成 Langfuse 进行跟踪和调试
- **自动评分**：全面的质量评分系统，评估 SQL 生成、合规性、执行和解释质量

## 环境要求

- Python >= 3.10, < 3.14
- OpenAI API 密钥

## 快速开始

### 1. 安装依赖

使用 uv 安装依赖：

```bash
# 安装 uv（如果还没有安装）
curl -LsSf https://astral.sh/uv/install.sh | sh

# 同步项目依赖
uv sync
```

### 2. 环境配置

创建 `.env` 文件并配置 OpenAI API 密钥：

```bash
OPENAI_API_KEY=your_openai_api_key_here
```

可选的 Langfuse 跟踪配置：

```bash
LANGFUSE_SECRET_KEY=your_secret_key
LANGFUSE_PUBLIC_KEY=your_public_key
LANGFUSE_HOST=http://localhost:3001
```

MCP 服务器配置（自动管理）：

```bash
# mcp_server 启动时自动更新
MCP_SERVER_URL=http://127.0.0.1:8123/sse

# main.py 执行期间自动更新
SQL_ASSISTANT_DB_PATH=/absolute/path/to/database.sqlite
```

### 3. 测试用例

项目在 `test_cases/` 目录中包含测试用例。每个测试用例包含：
- `database.sqlite`：SQLite 数据库文件
- `questions.json`：带元数据的测试问题
- `create_db.py`：重新生成数据库的脚本

## 使用方法

### 使用 test.py 快速开始（推荐）

`test.py` 脚本提供自动化测试与 MCP 服务器管理：

```bash
# 运行所有测试
python test.py

# 运行特定测试用例
python test.py --test-case 001

# 运行单个问题
python test.py --test-case 001 --question-index 5

# 限制每个用例的问题数
python test.py --max-questions 3

# 遇到错误继续执行
python test.py --continue-on-error
```

**功能特性**：
- **自动 MCP 管理**：自动启动和停止 MCP 服务器
- **端口检测**：自动检测可用端口（从 8123 开始）
- **环境同步**：更新 `.env` 中的 MCP_SERVER_URL
- **进程清理**：优雅的服务器关闭
- **测试摘要**：报告成功率和执行时间

**工作原理**：
1. 检查现有 MCP 服务器进程
2. 在可用端口启动 MCP 服务器
3. 等待服务器就绪
4. 按顺序运行测试用例
5. 生成摘要报告
6. 优雅地停止 MCP 服务器

### 手动工作流（高级）

手动控制，分别启动 MCP 服务器和编排器：

#### 步骤 1：启动 MCP 服务器

在 **终端 1** 中启动 MCP 服务器：

```bash
# 启动 MCP 服务器（自动检测空闲端口）
uv run mcp_server

# 或指定端口
uv run mcp_server --port 8123

# 或指定主机
uv run mcp_server --host 0.0.0.0 --port 8123
```

服务器将：
- 自动检测可用端口（从 8123 开始）
- 更新 `.env` 文件中的 `MCP_SERVER_URL`
- 显示："Server listening on 127.0.0.1:8123"

**保持此终端运行！**

#### 步骤 2：运行编排器

在 **终端 2** 中运行编排器：

```bash
# 运行特定测试问题
python src/orchestrator/orchestrator.py --test-case 001 --question-index 0

# 运行不同的测试用例
python src/orchestrator/orchestrator.py --test-case ecommerce --question-index 2
```

#### 工作流步骤

编排器协调三个 CrewAI crew：

1. **SQL Generation Crew**
   - SQL Generator 智能体：从自然语言创建初始查询
   - SQL Reviewer 智能体：验证和优化查询
   - 工具：`get_database_schema`, `get_table_sample`, `validate_sql_syntax`
   - 返回：审查后的 SQL 查询

2. **Compliance Checker Crew**
   - Compliance Officer 智能体：根据安全策略验证
   - 无工具（基于策略检查）
   - 检查 PII 暴露、危险模式
   - 返回：带 PASS/FAIL 判决的合规报告

3. **查询执行**（编排器）
   - 在数据库执行已批准的 SQL
   - 返回查询结果

4. **Result Interpreter Crew**
   - Business Analyst 智能体：生成洞察和建议
   - 无工具（仅解释）
   - 返回：格式化的业务解释

#### 输出

执行结果显示在控制台中，包括：
- 生成和审查的 SQL 查询
- 合规检查结果
- 查询执行结果
- 结果的业务解释
- 用于调试的 Langfuse 跟踪 ID

### 组件详情

#### mcp_server.py - 数据库工具服务器

通过 MCP 协议提供数据库访问工具。

**使用**：
```bash
# 自动检测端口（推荐）
uv run mcp_server

# 指定端口
uv run mcp_server --port 8123

# 绑定到所有接口
uv run mcp_server --host 0.0.0.0
```

**行为**：
- 自动检测可用端口（从 8123 开始）
- 更新 `.env` 文件中的 `MCP_SERVER_URL`
- 通过 SSE（服务器推送事件）传输暴露工具
- 作为独立进程运行

**可用工具**：
1. `run_sql_query` - 执行 SQL 查询
2. `get_database_schema` - 获取完整架构和样本
3. `get_table_sample` - 从表中采样行
4. `validate_sql_syntax` - 验证 SQL 语法
5. `get_column_stats` - 获取列统计信息

**数据库路径配置**：
- 从 `SQL_ASSISTANT_DB_PATH` 环境变量读取
- 由编排器在工作流执行前更新
- 实现跨进程数据库访问

#### orchestrator.py - 主入口点

通过管理三个 CrewAI crew 协调完整工作流。

**使用**：
```bash
# 运行单个测试问题
python src/orchestrator/orchestrator.py --test-case 001 --question-index 0
```

**职责**：
- 初始化三个专门的 crew（SQL Generation、Compliance、Interpretation）
- 管理跨 crew 的工作流执行
- 在数据库执行 SQL
- 保存带评分的执行结果
- 集成 Langfuse 追踪

**架构**：
- 所有 crew 在同一进程中运行
- Crew 通过 `MCPServerAdapter` 访问 MCP 工具
- Crew 之间直接通信
- 共享 LLM 和 MCP 适配器实例

## 项目结构

```
SQL_assistant-MCP/
├── src/
│   ├── crews/                          # CrewAI crew 定义
│   │   ├── sql_generation/             # SQL 生成 crew
│   │   │   ├── __init__.py
│   │   │   ├── crew.py                 # Crew 配置
│   │   │   ├── agents.yaml             # 智能体定义
│   │   │   └── tasks.yaml              # 任务定义
│   │   ├── compliance_checker/         # 合规 crew
│   │   │   ├── __init__.py
│   │   │   ├── crew.py
│   │   │   ├── agents.yaml
│   │   │   └── tasks.yaml
│   │   └── result_interpreter/         # 解释 crew
│   │       ├── __init__.py
│   │       ├── crew.py
│   │       ├── agents.yaml
│   │       └── tasks.yaml
│   ├── orchestrator/
│   │   ├── __init__.py
│   │   └── orchestrator.py             # 主入口点
│   ├── shared/
│   │   ├── __init__.py
│   │   ├── factory.py                  # LLM 和适配器工厂
│   │   └── models.py                   # Pydantic 模型
│   └── tools/
│       ├── mcp_server.py               # MCP 数据库工具服务器
│       ├── db_helper.py                # 数据库操作
│       └── cost_helper.py              # 成本跟踪
├── test_cases/                         # 测试数据库和问题
│   ├── 001/, 002/, 003/, ...           # 编号的测试用例
│   │   ├── database.sqlite             # SQLite 数据库
│   │   ├── questions.json              # 测试问题
│   │   └── create_db.py                # 数据库生成器
├── test_results/                       # 测试执行结果
├── test.py                             # 自动化测试运行器
├── scoring.py                          # 质量评分系统
├── pyproject.toml                      # 依赖（MCP、CrewAI）
├── .env                                # 环境配置
└── README.md                           # 本文件
```

## 多智能体系统

### SQL Generation Crew

**位置**：`src/crews/sql_generation/`

**智能体**：
1. **SQL Generator**
   - 角色：高级数据分析师
   - 将自然语言转换为 SQL 查询
   - 工具：`get_database_schema`, `get_table_sample`, `get_column_stats`

2. **SQL Reviewer**
   - 角色：SQL 代码审查员
   - 审查和优化 SQL 正确性
   - 工具：`validate_sql_syntax`, `get_database_schema`

**输出**：`reviewed_sqlquery`

### Compliance Checker Crew

**位置**：`src/crews/compliance_checker/`

**智能体**：
- **Compliance Officer**
  - 角色：数据隐私和治理官
  - 根据安全策略验证查询
  - 检查 PII 暴露和策略合规
  - 无工具（基于策略检查）

**输出**：`compliance_report`（带判决）

### Result Interpreter Crew

**位置**：`src/crews/result_interpreter/`

**智能体**：
- **Business Analyst**
  - 角色：商业智能分析师
  - 将查询结果转化为洞察
  - 提供可操作的建议
  - 无工具（仅解释）

**输出**：`title`, `summary`, `insights`, `recommendations`

## 配置

### 环境变量

必需：
- `OPENAI_API_KEY`：用于 LLM 操作的 OpenAI API 密钥

可选（用于跟踪）：
- `LANGFUSE_SECRET_KEY`：Langfuse 密钥
- `LANGFUSE_PUBLIC_KEY`：Langfuse 公钥
- `LANGFUSE_HOST`：Langfuse 服务器 URL（默认：http://localhost:3001）

### 模型配置

默认模型：`gpt-4o-mini`

要修改模型，请更新智能体定义中的 `config/agents.yaml`。

### 测试用例格式

`questions.json` 中的问题遵循此结构：

```json
{
  "test_case_name": "示例测试用例",
  "description": "测试用例描述",
  "questions": [
    {
      "id": 0,
      "question": "总收入是多少？",
      "category": "聚合",
      "difficulty": "简单"
    }
  ]
}
```

## 评分系统

SQL 助手包含自动质量评分系统，从四个维度评估每次执行：

### 评分维度

1. **SQL 质量（30 分）**
   - 生成有效 SQL（15 分）
   - SQL 结构正确（10 分）
   - 无危险模式（5 分）

2. **合规检查（30 分）**
   - 执行合规检查（10 分）
   - 查询通过合规（20 分）

3. **执行成功（20 分）**
   - 查询成功执行（20 分）

4. **结果解释（20 分）**
   - 提供解释（10 分）
   - 有意义的分析（10 分）

评分系统特点：
- **严格性**：对关键失败零容忍
  - SQL注释（如 `-- Cannot answer`）= 0分
  - 执行失败 = 0分
  - 合规FAIL = 0分
  - "Query not executed due to compliance" = 0分
- **联动惩罚**：对结果不一致的情况额外惩罚
  - 如果SQL质量 ≥ 25/30但执行失败 → SQL扣除30%
  - 示例：SQL语法完美(30→21)但查询因表不存在而失败
  - 确保评分反映实际可用性，而非仅语法正确性
- **准确性**：正确识别合规报告中的PASS/FAIL判决
- **泛用性**：适用于不同数据库类型和查询复杂度
- **清晰性**：明确的评分标准，客观评估

### 评分等级

- **A+（95-100）**：优秀
- **A（90-94）**：卓越
- **B+（85-89）**：非常好
- **B（80-84）**：良好
- **C+（75-79）**：中上
- **C（70-74）**：中等
- **D（60-69）**：中下
- **F（0-59）**：需要改进

### 评分输出

每个执行日志（`execution_log.json`）包含一个 `score` 字段：
- `total_score`：总分（0-100）
- `grade`：字母等级（A+ 到 F）
- `breakdown`：每个维度的详细得分
- `summary`：评估文本摘要

示例 - 成功查询：
```json
{
  "score": {
    "total_score": 90,
    "grade": "A",
    "breakdown": {
      "sql_quality": {"score": 30, "details": ["✓ Valid SQL query generated (15/15)", "✓ Proper SELECT structure (10/10)", "✓ No dangerous patterns (5/5)"]},
      "compliance": {"score": 30, "details": ["✓ Compliance check performed (10/10)", "✓ Query passed compliance - VERDICT: PASS (20/20)"]},
      "execution": {"score": 20, "details": ["✓ Query executed successfully (20/20)"]},
      "interpretation": {"score": 10, "details": ["✓ Interpretation provided (10/10)", "✗ Lacks analytical depth (0/10)"]}
    }
  }
}
```

示例 - 失败查询（无SQL）：
```json
{
  "score": {
    "total_score": 10,
    "grade": "F",
    "breakdown": {
      "sql_quality": {"score": 0, "details": ["✗ No SQL query generated (0/15)"]},
      "compliance": {"score": 10, "details": ["✓ Compliance check performed (10/10)", "✗ Query failed compliance - VERDICT: FAIL (0/20)"]},
      "execution": {"score": 0, "details": ["✗ Query blocked by compliance check (0/20)"]},
      "interpretation": {"score": 0, "details": ["✗ No valid interpretation - query not executed (0/20)"]}
    }
  }
}
```

示例 - 失败查询（SQL语法正确但执行失败）：
```json
{
  "score": {
    "total_score": 41,
    "grade": "F",
    "breakdown": {
      "sql_quality": {
        "score": 21,
        "details": [
          "✓ Valid SQL query generated (15/15)",
          "✓ Proper SELECT structure (10/10)",
          "✓ No dangerous patterns (5/5)",
          "⚠ Penalty applied: SQL passed syntax check but execution failed (30→21)"
        ]
      },
      "compliance": {"score": 10, "details": ["✓ Compliance check performed (10/10)", "✗ Query failed compliance - VERDICT: FAIL (0/20)"]},
      "execution": {"score": 0, "details": ["✗ Query execution failed with errors (0/20)"]},
      "interpretation": {"score": 10, "details": ["✓ Interpretation provided (10/10)", "✗ Lacks analytical depth (0/10)"]}
    }
  }
}
```

## 开发

### 使用 uv

本项目使用 `uv` 进行依赖管理：

- **快速**：依赖解析比 pip 更快
- **可重现**：锁定文件确保一致的环境
- **简单**：自动虚拟环境管理

### 添加依赖

```bash
# 添加新依赖
uv add package_name

# 更新依赖
uv sync
```

### 安全考虑

- 切勿在生产数据库上运行未经审查的查询
- 尽可能使用只读数据库连接
- 配置最小权限的数据库用户
- 监控生成的 SQL 查询是否有可疑模式

## 故障排除

### MCP 服务器问题

**"Timeout waiting for host:port"**
- MCP 服务器在 30 秒内未能启动
- 检查：`python src/SQL_assistant/tools/mcp_server.py` 是否有错误
- 检查端口可用性：`lsof -i :8123`

**"Database path not set" 错误**
- MCP 服务器无法访问数据库路径
- **解决方案**：确保 `main.py` 在工作流之前设置数据库路径
- **检查**：`.env` 文件包含 `SQL_ASSISTANT_DB_PATH`
- **手动修复**：`echo "SQL_ASSISTANT_DB_PATH=/path/to/db.sqlite" >> .env`

**MCP 服务器端口已被使用**
- 服务器自动检测下一个可用端口（8124, 8125...）
- 无需手动干预
- 检查 `.env` 中的实际端口：`cat .env | grep MCP_SERVER_URL`

**MCP 服务器未停止**
- `test.py` 通过 terminate → kill 自动处理
- 手动清理：`pkill -f mcp_server.py` 或 `lsof -ti :8123 | xargs kill -9`

### 常见问题

**依赖安装失败**
```bash
# 清除缓存并重新安装
uv cache clean
uv sync --reinstall

# 安装 MCP 依赖
uv pip install -e .
```

**OpenAI API 错误**
- 验证 `.env` 文件中的 API 密钥
- 检查 API 配额和速率限制
- 确保与 OpenAI 服务的网络连接

**找不到测试用例**
```bash
# 列出可用测试用例
uv run python -m SQL_assistant.main --list-cases

# 验证测试用例结构
ls test_cases/<case_name>/
```

**模块导入错误**
```bash
# 确保从项目根目录运行
cd /path/to/SQL_assistant-MCP

# 安装包
uv pip install -e .

# 作为模块运行
uv run python -m SQL_assistant.main --list-cases
```

## 扩展项目

### 添加测试用例

1. 创建目录：`test_cases/<new_case_name>/`
2. 添加包含数据库的 `database.sqlite`
3. 创建包含测试问题的 `questions.json`
4. 可选：添加 `create_db.py` 以重新生成数据库

### 自定义智能体

智能体行为在 `src/SQL_assistant/config/` 中定义：
- `agents.yaml`：智能体角色、目标和背景故事
- `tasks.yaml`：任务描述和预期输出

修改这些文件可以调整智能体行为，无需更改代码。

### 支持其他数据库

要支持 SQLite 之外的数据库：
1. 扩展 `src/SQL_assistant/tools/mcp_server.py`
2. 在工具函数中添加新数据库类型的连接处理
3. 更新架构检索逻辑
4. 使用新数据库实例进行测试

### 理解 MCP 架构

详细信息请参阅：
- **[MCP_MIGRATION.md](./MCP_MIGRATION.md)**：完整的 MCP 架构指南
- **[DATABASE_PATH_FIX.md](./DATABASE_PATH_FIX.md)**：跨进程数据库路径解决方案
- **[TEST_RUNNER.md](./TEST_RUNNER.md)**：自动化测试与 MCP 管理
- **[QUICKSTART_MCP.md](./QUICKSTART_MCP.md)**：MCP 快速设置指南