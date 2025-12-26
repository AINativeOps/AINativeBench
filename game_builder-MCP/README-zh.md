# Game Builder Crew

基于CrewAI框架的AI驱动游戏开发工具，能够从自然语言描述自动生成Python游戏代码。

## 功能特性

- 🎮 **AI游戏生成**: 将游戏描述转换为可玩的Python游戏
- 🔧 **多种接口**: 命令行、Web API和Streamlit网页界面
- 🛠 **代码验证**: 自动语法检查和AI驱动的错误修复
- 📁 **结果管理**: 有组织的执行结果和元数据追踪
- 🧪 **测试用例**: 5个预置游戏示例（贪吃蛇、吃豆人、俄罗斯方块、太空侵略者）
- 🔍 **Langfuse追踪**: 可选的AI agent执行完整可观测性
- 🤖 **自定义工具**: 代码验证工具集成到AI agents

## 项目结构

```
game_builder/
├── src/game_builder_crew/
│   ├── main.py              # 主入口点 - CLI界面
│   ├── crew.py              # CrewAI agents和任务配置
│   ├── api_server.py        # Flask REST API服务器
│   ├── app.py               # Streamlit网页界面
│   ├── config/
│   │   ├── agents.yaml      # AI agent定义
│   │   └── tasks.yaml       # 任务流程定义
│   └── tools/
│       ├── code_validator_tool.py  # Python代码验证工具
│       └── __init__.py      # 工具导出
├── test_cases/              # 预置游戏描述JSON文件
│   ├── snake.json           # 贪吃蛇游戏模板
│   ├── pacman_classic.json  # 完整功能吃豆人
│   ├── pacman_simple.json   # 简化版吃豆人
│   ├── tetris.json          # 俄罗斯方块游戏
│   ├── space_invaders.json  # 太空侵略者
│   └── README.md            # 测试用例文档
├── test_results/            # 生成的游戏和执行日志
│   └── execution_YYYYMMDD_HHMMSS/  # 时间戳结果目录
│       ├── generated_game.py       # 生成的游戏代码
│       ├── game_description.txt    # 输入描述
│       ├── validation_result.json  # 代码验证结果
│       ├── execution_metadata.json # 执行元数据 + trace_id
│       ├── langfuse_trace.json     # Langfuse追踪数据（如果启用）
│       └── README.md               # 结果文档
├── test.py                  # 批量测试脚本
├── pyproject.toml           # 项目依赖
├── .env                     # 环境变量（从.env.example创建）
└── .env.example             # 环境变量模板
```

## 核心组件

### 1. main.py - 命令行界面（主入口点）

**用途**: 游戏生成的主要入口点，具有全面功能。

**位置**: `src/game_builder_crew/main.py`

**⚠️ 前置条件**: MCP服务器必须运行（手动启动或通过 `test.py` 启动）

**关键函数**:
- `run(json_filename)` - 主游戏生成编排
  - 创建带时间戳的执行目录
  - 从JSON文件加载游戏描述
  - 使用MCP adapter初始化GameBuilderCrew
  - 管理Langfuse追踪生命周期（可选）
  - 使用上下文管理器处理CrewAI执行
  - 提取和验证生成的代码
  - 如果验证失败则触发AI驱动的修复
  - 保存所有结果和元数据
  - 清理MCP adapter连接

- `validate_generated_code(code, timeout)` - Python代码验证
  - 为代码创建临时文件
  - 使用 `py_compile` 验证编译
  - 验证AST解析
  - 返回 (success: bool, message: str)

- `fix_code_with_ai(original_code, error_message, game_description, max_retries)` - AI错误修复
  - 迭代修复，最多5次重试
  - 使用错误上下文构建修复提示
  - 重新运行CrewAI crew进行代码修正
  - 在每次迭代中验证修复的代码
  - 返回 (fixed_code: str, success: bool)

- `extract_pure_code(crew_output)` - 从CrewOutput提取代码
  - 处理多种输出格式（raw, result, output）
  - 从markdown代码块提取代码（```python, ```）
  - 回退到import语句检测
  - 返回干净的Python代码字符串

- `load_game_from_json(filename)` - 游戏描述加载器
  - 从 `test_cases/<filename>` 读取
  - 解析JSON并提取 "description" 字段
  - 返回游戏描述字符串

- `list_available_test_cases()` - 测试用例发现
  - 扫描 `test_cases/*.json`
  - 返回可用测试文件名列表

- `retrieve_and_save_trace(trace_id, execution_dir)` - Langfuse追踪检索
  - 尝试最多5次重试，每次间隔2秒
  - 处理追踪传播延迟
  - 保存追踪到 `langfuse_trace.json`
  - 如果检索失败则创建错误文件

- `create_execution_directory()` - 结果目录创建
  - 创建 `test_results/execution_YYYYMMDD_HHMMSS/`
  - 返回用于结果存储的Path对象

- `save_execution_results(...)` - 综合结果保存
  - 保存 game_description.txt
  - 保存 generated_game.py
  - 保存 validation_result.json
  - 保存 execution_metadata.json（包含trace_id、计时）
  - 创建包含说明的 README.md

**功能特性**:
- ✅ 基于JSON的游戏描述输入（必需）
- ✅ 通过MCPServerAdapter连接MCP服务器
- ✅ 自动代码验证和语法检查
- ✅ AI驱动的错误检测和修复（最多5次重试）
- ✅ Langfuse追踪集成（可选，自动检测可用性）
- ✅ 详细的执行元数据和计时（execution_time_seconds）
- ✅ 有组织地保存结果到带时间戳的目录
- ✅ 优雅的错误处理，包括ConnectionError检测
- ✅ 自动MCP adapter清理（通过finally块）

**命令行参数**:
- `--json <filename>` 或 `-j <filename>` - 指定 `test_cases/` 中的JSON测试用例文件（必需）
- `--list` 或 `-l` - 列出所有可用的测试用例文件

**执行流程**:
1. 解析参数（--json 或 --list）
2. 加载环境变量（.env）
3. 初始化Langfuse（如果可用）
4. 创建带时间戳的执行目录
5. 从JSON加载游戏描述
6. 初始化GameBuilderCrew（连接到MCP服务器）
7. **[with mcp_adapter]** MCP生命周期上下文管理器
8. **[with langfuse span]** 可选的追踪上下文
9. 执行 crew.kickoff() 生成游戏
10. 从CrewOutput提取纯代码
11. 验证生成的代码
12. 如果验证失败，尝试AI驱动的修复
13. 计算执行时间
14. 刷新Langfuse数据
15. 检索并保存追踪（带重试）
16. 保存所有结果到执行目录
17. **[finally]** 清理crew MCP adapter
18. 处理MCP服务器不可用时的ConnectionError
19. 返回最终代码或None

### 2. test.py - 自动化测试与MCP服务器管理

**用途**: 自动化测试工具，管理MCP服务器生命周期并按顺序运行所有测试用例。

**关键特性**:
- ✅ **自动MCP服务器管理**: 自动启动和停止MCP服务器
- ✅ **端口检测**: 从 `.env` 文件读取服务器启动后的实际端口
- ✅ **端口就绪检查**: 在运行测试前等待TCP端口就绪
- ✅ **优雅关闭**: 两阶段关闭（terminate → kill）确保干净退出
- ✅ **环境同步**: 更新 `MCP_SERVER_URL` 环境变量以保持一致性

**工作原理**:
1. 启动MCP服务器进程（从8123开始自动检测空闲端口）
2. 等待2秒以便服务器启动并更新 `.env` 文件
3. 从 `.env` 文件的 `MCP_SERVER_URL` 读取实际端口
4. 使用TCP连接测试验证端口就绪（30秒超时）
5. 更新环境变量用于测试执行
6. 扫描 `test_cases/` 目录中的所有 `.json` 文件
7. 对每个测试用例执行 `main.py --json <file>`
8. 显示每个测试的实时输出
9. 报告带退出码的PASS/FAIL状态
10. **[finally]** 优雅地关闭MCP服务器

**核心函数**:
- `wait_for_port(host, port, timeout)` - 带重试逻辑的TCP端口就绪检查
- `run_tests()` - 带MCP生命周期管理的主测试编排

**用途**: 非常适合CI/CD流水线、回归测试，以及在所有游戏类型中验证系统更改，无需手动管理服务器。

### 3. crew.py - AI Agent框架

**用途**: 定义CrewAI agents及其协作工作流。

**定义的Agents**:
- **高级工程师Agent**: 从描述生成游戏代码
- **QA工程师Agent**: 审查代码错误和质量（拥有代码验证工具）
- **首席QA工程师**: 最终质量保证（拥有代码验证工具）

**配置**: 
- 从 `config/agents.yaml` 和 `config/tasks.yaml` 读取
- 配置LLM（默认OpenAI GPT-4o）
- 集成自定义代码验证工具

### 4. tools/ - 自定义工具系统

**用途**: 提供AI agents在执行过程中可调用的可复用工具。

**可用工具**:
- `validate_python_code(code: str) -> str` - 验证Python代码语法、编译和结构

**工具功能**:
- 使用 `py_compile` 进行语法验证
- AST解析用于代码结构验证
- 超时保护（10秒）
- 自动临时文件清理
- 性能优化缓存

**集成**: 工具分配给 `crew.py` 中的QA agents，用于任务执行期间的自主代码验证。

### 5. api_server.py - REST API服务器

**用途**: 基于Flask的HTTP API，用于远程游戏生成。

**端点**: `POST /run_game_crew`

**请求格式**:
```json
{
  "game": "游戏描述..."
}
```

**功能特性**:
- RESTful API设计
- JSON请求/响应
- 错误处理和日志记录
- 适合与其他服务集成

### 6. app.py - Streamlit网页界面

**用途**: 用户友好的Web UI，用于游戏生成。

**功能特性**:
- 游戏描述文本输入区域
- 生成按钮触发游戏创建
- 实时代码显示
- 与Flask API后端集成
- 响应式网页设计

## 安装

### 前置要求
- Python 3.10或3.11

### 设置步骤
1. 克隆仓库
2. 安装依赖：
   ```bash
   pip install -e .
   # 或使用 uv（推荐）
   uv sync
   ```
3. 配置环境变量：
   ```bash
   # 创建 .env 文件
   OPENAI_API_KEY=your_openai_api_key
   OPENAI_API_BASE=your_api_base_url  # 可选
   MODEL_NAME=gpt-4o                   # 可选
   MCP_SERVER_URL=http://127.0.0.1:8123/sse  # 可选，显示默认值
   ```

## MCP架构（模型上下文协议）

本项目使用 **MCP SSE（服务器推送事件）架构** 进行工具管理。工具通过独立的MCP服务器公开，而不是硬编码到应用程序中。

### 为什么使用MCP？

- **关注点分离**: 工具作为独立服务运行
- **可复用性**: 工具可在多个项目间共享
- **可扩展性**: 工具服务器可分布式部署和负载均衡
- **热重载**: 更新工具无需重启主应用
- **语言无关**: 工具可用任何语言实现

### 两种使用模式

#### 模式1: 自动MCP管理（推荐 - 通过test.py）

**适用于**: 批量测试、CI/CD、自动化工作流

`test.py` 脚本自动管理MCP服务器生命周期：
- ✅ 自动启动MCP服务器
- ✅ 自动检测并等待可用端口
- ✅ 顺序运行所有测试用例
- ✅ 完成或中断时自动停止服务器

```bash
# 单条命令 - 一切都是自动的
python test.py
# 或使用 uv
uv run test.py
```

**内部执行过程**:
1. 启动MCP服务器（从8123开始自动检测空闲端口）
2. 等待服务器更新 `.env` 文件中的实际端口
3. 通过TCP连接验证端口就绪
4. 更新环境变量
5. 运行 `test_cases/*.json` 中的所有测试用例
6. 优雅地关闭MCP服务器（terminate → kill）

#### 模式2: 手动MCP管理（用于开发）

**适用于**: 开发、调试、运行单个测试

在一个终端手动启动MCP服务器，然后在另一个终端运行测试：

```bash
# 终端1: 启动MCP服务器（自动检测空闲端口）
uv run mcp_server

# 或使用自定义配置
uv run mcp_server --port 8124 --host 0.0.0.0
```

**服务器输出**:
```
🔍 Auto-detected free port: 8123
✅ Updated .env: MCP_SERVER_URL=http://127.0.0.1:8123/sse
Starting MCP server on 127.0.0.1:8123
Available tools: validate_python_code
SSE endpoint: http://127.0.0.1:8123/sse
```

```bash
# 终端2: 运行主应用
uv run src/game_builder_crew/main.py --json snake.json
```

### MCP服务器详情（mcp_server.py）

**位置**: `src/game_builder_crew/tools/mcp_server.py`

**用途**: 独立的HTTP/SSE服务器，通过模型上下文协议公开AI agent工具。

**可用工具**:
- `validate_python_code(code: str) -> str` - Python代码语法和结构验证
  - 使用 `py_compile` 进行语法验证
  - AST解析用于代码结构验证
  - 超时保护（10秒）
  - 自动临时文件清理

**关键特性**:
- 🔌 **自动端口检测**: 从8123开始自动查找空闲端口
- 📝 **自动.env更新**: 使用实际端口更新 `.env` 文件中的 `MCP_SERVER_URL`
- 🌐 **SSE传输**: 使用服务器推送事件进行实时通信
- 🔧 **FastMCP框架**: 基于 `mcp.server.fastmcp` 构建，可靠地公开工具

**默认配置**:
- 主机: `127.0.0.1`
- 端口: `8123`（如被占用则自动递增：8123 → 8124 → 8125...）
- SSE端点: `http://127.0.0.1:8123/sse`

**命令行选项**:
```bash
uv run mcp_server --help

# 选项：
# --port PORT         监听的端口（默认：从8123开始自动检测）
# --host HOST         绑定的主机（默认：127.0.0.1）
# --no-env-update     不自动更新.env文件
```

**核心函数**:
- `find_free_port(start_port, max_attempts)` - 搜索可用端口
- `update_env_file(port, host)` - 使用实际MCP_SERVER_URL更新 `.env`
- `main(argv)` - 使用uvicorn启动服务器

**启动行为**:
1. 解析命令行参数（port, host, no-env-update标志）
2. 如果未指定端口，调用 `find_free_port()` 从8123开始
3. 使用 `MCP_SERVER_URL=http://host:port/sse` 更新 `.env` 文件
4. 创建FastMCP SSE应用
5. 设置路由（/, /sse/, /sse）
6. 启动uvicorn服务器

**手动启动示例**:
```bash
# 自动检测端口并更新.env
uv run mcp_server

# 使用特定端口
uv run mcp_server --port 9000

# 绑定到所有接口
uv run mcp_server --host 0.0.0.0 --port 8123

# 不更新.env文件
uv run mcp_server --port 8123 --no-env-update
```

### MCP故障排除

**错误: "Could not connect to MCP server"**
- **原因**: MCP服务器未运行
- **解决方案**: 在单独的终端启动MCP服务器：
  ```bash
  uv run mcp_server
  ```

**端口已被占用**
- **自动解决**: 服务器会自动查找下一个空闲端口并更新 `.env`
  ```bash
  uv run mcp_server
  # 自动尝试 8123 → 8124 → 8125 ... 直到找到空闲端口
  ```
- **手动指定**: 如需指定特定端口
  ```bash
  uv run mcp_server --port 9000
  ```

**工具不可用**
- **检查**: MCP服务器日志应显示 "Available tools: validate_python_code"
- **验证**: SSE端点可在 `http://127.0.0.1:8123/sse` 访问

## 使用方法

### 1. main.py - 命令行界面（主要方法）

**⚠️ 注意**: 运行 main.py 之前必须先启动MCP服务器（或使用 `test.py` 自动管理）

#### 基本使用

**从测试用例生成游戏**:
```bash
python src/game_builder_crew/main.py --json snake.json
# 或使用短格式
python src/game_builder_crew/main.py -j snake.json

# 使用 uv（推荐）
uv run src/game_builder_crew/main.py --json snake.json
```

**列出所有可用测试用例**:
```bash
python src/game_builder_crew/main.py --list
# 或短格式
python src/game_builder_crew/main.py -l
```

#### 输出

命令会在 `test_results/` 下生成带时间戳的目录：

```
test_results/execution_20251007_154232/
├── generated_game.py         # ✅ 可直接运行的Python游戏
├── game_description.txt       # 输入的游戏需求
├── validation_result.json     # 代码质量检查结果
├── execution_metadata.json    # 执行详情 + trace_id
├── langfuse_trace.json        # 完整AI追踪（如果启用Langfuse）
└── README.md                  # 运行游戏的说明
```

#### 示例工作流

```bash
# 1. 列出可用游戏
python src/game_builder_crew/main.py --list

# 输出：
# Available test files:
#   - snake.json
#   - pacman_classic.json
#   - tetris.json
#   - space_invaders.json
#   - pacman_simple.json

# 2. 生成贪吃蛇游戏
python src/game_builder_crew/main.py --json snake.json

# 3. 运行生成的游戏
python test_results/execution_20251007_154232/generated_game.py
```

#### 错误处理

如果代码验证失败，系统会自动：
1. 检测语法错误
2. 将错误详情发送给AI进行修复
3. 最多重试5次
4. 报告最终状态

```bash
# 带自动修复的示例输出：
Validating generated code...
❌ Code validation failed: SyntaxError: invalid syntax
Attempting to fix code with AI...
✅ Code fix successful!
```

### 2. test.py - 自动化批量测试与MCP服务器管理

**用途**: 全自动测试，处理MCP服务器生命周期并顺序运行所有测试用例。

**🎯 核心优势**: 无需手动启动/停止MCP服务器 - 一切都是自动的！

**使用方法**:
```bash
python test.py
# 或使用 uv
uv run test.py
```

**环境变量**（可选）:
```bash
# 使用特定端口（否则自动检测）
MCP_PORT=9000 python test.py

# 使用特定主机和端口
MCP_HOST=0.0.0.0 MCP_PORT=9000 python test.py
```

**执行内容**:
1. 🚀 **启动MCP服务器** 在后台（自动检测空闲端口）
2. ⏳ **等待服务器** 更新 `.env` 文件（2秒）
3. 📝 **读取实际端口** 从 `.env` 文件的 `MCP_SERVER_URL`
4. ✅ **验证端口就绪** 使用TCP连接测试（30秒超时）
5. 🔗 **更新环境变量** `MCP_SERVER_URL`
6. 🧪 **查找所有测试用例** 在 `test_cases/*.json`
7. 🔄 **运行每个测试** 通过 `main.py --json <file>`
8. 📊 **报告结果** 带PASS/FAIL和退出码
9. 🛑 **停止MCP服务器** 优雅关闭（即使Ctrl+C或出错）

**示例输出**:
```
🚀 Starting MCP server: python src/game_builder_crew/tools/mcp_server.py --host 127.0.0.1
⏳ Waiting for MCP server to start...
🔍 Auto-detected free port: 8125
✅ Updated .env: MCP_SERVER_URL=http://127.0.0.1:8125/sse
📝 Detected MCP server port from .env: 8125
⏳ Waiting for MCP server to be ready at 127.0.0.1:8125...
✅ MCP server is ready at http://127.0.0.1:8125
🔗 Using MCP server URL: http://127.0.0.1:8125/sse

Found 5 test files

============================================================
Test 1/5: snake.json
============================================================
## Welcome to the Game Crew
...
✓ [PASS] snake.json

============================================================
Test 2/5: tetris.json
============================================================
...
✓ [PASS] tetris.json

🛑 Stopping MCP server...
✅ MCP server stopped successfully
🎉 Done.
```

**优雅关闭**（处理Ctrl+C）:
- 首先尝试 `terminate()` 并等待10秒超时
- 如需要则回退到 `kill()`
- 始终清理服务器进程

**使用场景**:
- ✅ **CI/CD流水线集成** - 单条命令，无手动步骤
- ✅ **回归测试** - 代码更改后验证所有游戏
- ✅ **性能基准测试** - 一致的测试环境
- ✅ **端口冲突处理** - 自动检测下一个可用端口

### 3. api_server.py - REST API服务器

**用途**: 用于与其他服务或远程客户端集成的HTTP API。

#### 启动服务器：
```bash
python src/game_builder_crew/api_server.py
# 服务器启动在 http://localhost:5000
```

#### 发起API请求：
```bash
curl -X POST http://localhost:5000/run_game_crew \
  -H "Content-Type: application/json" \
  -d '{"game_description": "创建一个简单的俄罗斯方块游戏"}'
```

### 4. app.py - Streamlit网页界面

**用途**: 为非技术用户提供交互式Web UI。

#### 启动网页界面：
```bash
streamlit run src/game_builder_crew/app.py
# 在浏览器中打开 http://localhost:8501
```

#### 功能特性：
- 用户友好的游戏描述文本输入
- "生成游戏"按钮
- 实时代码预览
- 错误信息和状态更新
- 无需命令行知识

**使用场景**:
- 演示和展示
- 非技术用户访问
- 快速原型和实验

## 可用测试用例

项目在 `test_cases/` 目录中包含了几个预置的游戏示例：
- `snake.json` - 经典贪吃蛇游戏
- `pacman_simple.json` - 简化版吃豆人
- `pacman_classic.json` - 完整功能吃豆人
- `tetris.json` - 俄罗斯方块拼图游戏
- `space_invaders.json` - 太空侵略者射击游戏

## 输出和结果

生成的游戏和执行元数据会自动保存到 `test_results/` 目录中，包含以下带时间戳的目录：
- `generated_game.py` - 生成的Python游戏代码
- `game_description.txt` - 原始游戏需求
- `validation_result.json` - 代码验证结果
- `execution_metadata.json` - 完整的执行信息、时间数据和trace ID
- `langfuse_trace.json` - 完整的Langfuse追踪数据（如果启用追踪）
- `README.md` - 运行生成游戏的说明

## 可观察性

应用程序包含全面的可观察性功能：
- **执行元数据**: 生成过程的详细日志
- **验证跟踪**: 代码质量和错误分析
- **性能指标**: 时间和资源使用数据
- **Langfuse追踪**: AI agent完整执行追踪（可选）

### Langfuse追踪（可选）

系统支持可选的Langfuse追踪，用于详细观察AI agent的执行过程：

**功能特性**:
- 自动追踪CrewAI agent的执行
- 监控LLM调用（OpenAI API调用）
- 自动重试机制的trace检索
- Langfuse不可用时优雅降级

**设置步骤**:
1. 安装Langfuse依赖（已包含在`pyproject.toml`中）：
   ```bash
   pip install langfuse>=2.0.0 openinference-instrumentation-crewai openinference-instrumentation-litellm
   ```

2. 设置Langfuse服务器（参见[Langfuse文档](https://langfuse.com/docs/deployment/local)）

3. 在`.env`中配置环境变量：
   ```bash
   LANGFUSE_SECRET_KEY=your_secret_key
   LANGFUSE_PUBLIC_KEY=your_public_key
   LANGFUSE_HOST=http://localhost:3001
   ```

4. 正常运行 - 配置后会自动追踪：
   ```bash
   python src/game_builder_crew/main.py --json snake.json
   ```

**输出文件**（启用追踪时）:
- `langfuse_trace.json` - 包含所有agent和LLM交互的完整trace
- `execution_metadata.json` - 包含`trace_id`，可链接到Langfuse UI

**注意**: 系统在没有Langfuse的情况下也能完美工作。如果未配置，执行会正常继续，只是不进行追踪

## AI驱动的错误修复

系统包含智能错误修正功能：
- 生成后自动代码验证
- AI驱动的错误分析和修复
- 多次重试和渐进改进
- 鲁棒性的回退机制

## 贡献指南

1. Fork仓库
2. 创建功能分支
3. 进行更改
4. 如果适用，添加测试
5. 提交Pull Request

## 许可证

本项目为开源项目。请查看许可证文件了解详情。

## 支持

如有问题和疑问：
1. 查看现有的测试用例和文档
2. 查看 `test_results/` 中的执行日志
3. 提供详细错误信息并创建Issue
