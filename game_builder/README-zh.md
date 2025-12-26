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

**关键函数**:
- `run(json_filename)` - 主游戏生成函数
- `validate_generated_code(code)` - 验证Python代码语法
- `fix_code_with_ai(code, error, description)` - AI驱动的代码修复
- `load_game_from_json(filename)` - 从JSON加载游戏描述
- `list_available_test_cases()` - 列出可用测试用例文件
- `retrieve_and_save_trace(trace_id, dir)` - 检索Langfuse追踪

**功能特性**:
- 基于JSON的游戏描述输入（必需）
- 自动代码验证和语法检查
- AI驱动的错误检测和修复（最多3次重试）
- Langfuse追踪集成（可选）
- 详细的执行元数据和计时
- 有组织地保存结果到带时间戳的目录

**命令行参数**:
- `--json <filename>` 或 `-j <filename>` - 指定JSON测试用例文件（必需）
- `--list` 或 `-l` - 列出所有可用的测试用例文件

### 2. test.py - 批量测试脚本

**用途**: 自动化测试工具，按顺序运行所有测试用例。

**工作原理**:
1. 扫描 `test_cases/` 目录中的所有 `.json` 文件
2. 对每个测试用例执行 `main.py --json <file>`
3. 显示每个测试的实时输出
4. 报告每个测试用例的PASS/FAIL状态

**用途**: 用于验证系统更改在所有游戏类型中的效果。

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
   ```
3. 配置环境变量：
   ```bash
   # 创建 .env 文件
   OPENAI_API_KEY=your_openai_api_key
   OPENAI_API_BASE=your_api_base_url  # 可选
   MODEL_NAME=gpt-4o                   # 可选
   ```

## 使用方法

### 1. main.py - 命令行界面（主要方法）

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
3. 最多重试3次
4. 报告最终状态

```bash
# 带自动修复的示例输出：
Validating generated code...
❌ Code validation failed: SyntaxError: invalid syntax
Attempting to fix code with AI...
✅ Code fix successful!
```

### 2. test.py - 批量测试（测试所有游戏）

**用途**: 按顺序运行所有测试用例以验证系统。

**使用方法**:
```bash
python test.py
# 或使用 uv
uv run test.py
```

**功能**:
1. 查找 `test_cases/` 中的所有 `.json` 文件
2. 对每个文件运行 `main.py --json <file>`
3. 显示实时进度
4. 报告每个测试的PASS/FAIL状态

**示例输出**:
```
=== Testing snake.json ===
## Welcome to the Game Crew
[Langfuse] Tracing enabled
...
[PASS] snake.json

=== Testing tetris.json ===
## Welcome to the Game Crew
...
[PASS] tetris.json
```

**使用场景**:
- CI/CD管道集成
- 代码更改后的回归测试
- 不同游戏的性能基准测试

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
