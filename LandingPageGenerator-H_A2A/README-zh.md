# LandingPageGenerator-H_A2A

基于 CrewAI 和 Model Context Protocol (MCP) 的多智能体系统，从项目描述自动生成生产就绪的 Next.js 落地页。

## 概述

通过以下方式自动化落地页创建：
- **需求分析**：AI 智能体分析概念并定义受众
- **模板选择**：从预置模板中自动选择
- **内容生成**：组件级别的定制
- **质量验证**：自动化构建测试和错误修复

## 项目结构

```
LandingPageGenerator-H_A2A/
├── src/
│   ├── orchestrator/
│   │   └── orchestrator.py          # 主执行引擎
│   ├── crews/                       # 专业 AI 智能体团队
│   │   ├── idea_expansion/          # 创意分析团队
│   │   ├── template_selection/      # 模板选择团队
│   │   └── content_creation/        # 内容生成团队
│   ├── tools/
│   │   ├── mcp_server.py           # MCP 服务器 (HTTP/SSE)
│   │   └── generate_templates.py   # 模板工具
│   ├── shared/                      # 共享工具
│   └── templates/                   # 预置 Next.js 模板
├── test_cases/                      # 测试用例定义 (JSON)
├── test_results/                    # 生成的项目和结果
├── test.py                          # 批量测试运行器（自动设置）
├── setup_validation_env.py          # 验证缓存设置
└── .validation_cache/               # 预安装依赖
```

## 架构

### Model Context Protocol (MCP)

```
┌─────────────────────┐         ┌──────────────────────┐
│   MCP 服务器        │◄────────│  Orchestrator        │
│   (mcp_server.py)   │  HTTP/  │  (orchestrator.py)   │
│   端口 8150+        │  SSE    │                      │
│                     │         │                      │
│  工具:              │         │  团队:               │
│  - 网络搜索         │         │  - 创意扩展          │
│  - 文件操作         │         │  - 模板选择          │
│  - 模板管理         │         │  - 内容创建          │
└─────────────────────┘         └──────────────────────┘
```

## 前置要求

- Python 3.10-3.11
- Node.js 18+
- OpenAI API Key
- Bocha API Key（网络搜索）

## 安装

```bash
uv sync
# 或
pip install -e .
```

## 配置

复制 `.env.example` 到 `.env`：

```env
# OpenAI
OPENAI_API_BASE=https://api.openai.com/v1
OPENAI_API_KEY=your_key
MODEL_NAME=gpt-4o-mini

# 搜索 API
BOCHA_API_KEY=your_key

# MCP 服务器（自动更新）
MCP_SERVER_URL=http://127.0.0.1:8150/sse
```

## 使用方法

### 方式 1：自动化测试（推荐）

```bash
uv run test.py
```

**首次运行（自动设置）：**
```
🧪 Landing Page Generator Test Runner
==================================================
⚠️  验证缓存未找到
📦 正在设置验证环境（2-3 分钟，仅一次）...
✅ 验证环境设置完成！
🚀 启动 MCP 服务器...
✅ MCP 服务器就绪于 http://127.0.0.1:8150
📋 发现 3 个测试用例:
  1. wireless_earbuds_pro.json
  2. smart_home_camera.json
  3. robot_vacuum_slim.json
```

**后续运行：**
```
✅ 验证缓存已存在
🚀 启动 MCP 服务器...
✅ MCP 服务器就绪
```

**test.py 的功能：**
1. 自动检查验证缓存（`.validation_cache/`）
2. 如缺失，自动运行 `setup_validation_env.py`
3. 自动启动 MCP 服务器
4. 按顺序执行所有测试用例
5. 报告最终统计（通过/失败）

### 方式 2：手动执行

更精细的控制：

#### 步骤 1：设置验证缓存（一次性）

```bash
# 创建缓存（验证时间：3-5 分钟 → 30 秒）
python setup_validation_env.py

# 检查缓存状态
python setup_validation_env.py --check

# 测试缓存功能
python setup_validation_env.py --test

# 删除缓存
python setup_validation_env.py --clean
```

**缓存优势：**
- 预安装 Jest、Babel、Testing Library
- 所有验证运行中重用
- 验证速度提升 90%

#### 步骤 2：启动 MCP 服务器

**终端 1：**
```bash
# 自动检测端口并启动
uv run mcp_server

# 指定端口
uv run mcp_server --port 8151

# 不更新 .env
uv run mcp_server --no-update-env
```

**输出：**
```
🔍 自动检测到空闲端口: 8150
✅ 已更新 .env，MCP_SERVER_URL
🚀 在 127.0.0.1:8150 启动 MCP 服务器
📡 SSE 端点: http://127.0.0.1:8150/sse
```

**可用工具：**
- `bocha_websearch_tool` - 网络搜索
- `scrape_and_summarize_website` - 网页抓取
- `write_file_with_content` - 文件写入
- `read_file_content` - 文件读取
- `list_directory_contents` - 目录列表
- `learn_landing_page_options` - 模板发现
- `copy_landing_page_template_to_project_folder` - 模板复制

#### 步骤 3：运行 Orchestrator

**终端 2：**
```bash
# 列出测试用例
python src/orchestrator/orchestrator.py --list-test-cases
python src/orchestrator/orchestrator.py -l

# 运行特定测试
python src/orchestrator/orchestrator.py --test-case wireless_earbuds_pro.json
python src/orchestrator/orchestrator.py -t smart_home_camera.json

# 配置重试次数（默认：5）
python src/orchestrator/orchestrator.py -t test.json --max-retries 3
```

**orchestrator.py 的职责：**
- 加载和解析测试用例 JSON
- 编排三个 AI 团队
- 管理 MCP 工具连接
- 运行质量保证和自动修复
- 将结果归档到 `test_results/`

## 测试用例格式

```json
{
  "name": "wireless_earbuds_pro",
  "description": "具有主动降噪功能的高端无线耳机",
  "category": "consumer_electronics",
  "idea": "配备先进 ANC 技术的高端无线耳机...",
  "key_features": [
    "主动降噪",
    "30小时续航"
  ]
}
```

**必需字段：**
- `name`：项目标识符
- `description`：简要概述
- `idea`：详细需求（核心字段）

**可选字段：**
- `category`：分类
- `key_features`：功能列表


## AI 智能体工作流

### 1. IdeaExpansionCrew（创意扩展团队）
**智能体：** 高级创意分析师、高级策略师

**流程：**
- 分析项目概念和市场趋势
- 研究类似产品/服务
- 定义目标受众和定位
- 输出全面的项目规格说明

### 2. TemplateSelectionCrew（模板选择团队）
**智能体：** 高级 React 工程师

**流程：**
- 审查扩展的创意和可用模板
- 选择最合适的模板
- 将模板复制到 `tmp/workdir/`
- 使用项目元数据更新 `package.json`
- 返回组件文件列表

### 3. ContentCreationCrew（内容创建团队）
**智能体：** 高级内容编辑

**流程：**
- 遍历组件文件
- 为每个组件生成定制内容
- 保留 React/Next.js 结构
- 执行质量检查

### 4. 质量保证（自动化）

**验证检查：**
- 结构完整性
- 依赖验证
- 构建成功（`npm run build`）
- 测试执行（`npm test`）

**自动化修复**（最多 5 次重试）：
- 无效字符移除（反斜杠、零宽空格）
- 导出修正（命名导出 → 默认导出）
- 从 `.jsx` 移除 TypeScript 语法
- 添加缺失的导入
- 创建 layout 文件
- Babel/Jest 配置

## 输出结构

```
test_results/20251023_224748_smart_home_camera/
├── session_info.json                    # 元数据、执行时间
├── smart_home_camera_generated_project.zip  # 完整的 Next.js 项目
├── validation_results.json              # 构建/测试结果、错误
└── test_case.json                       # 原始输入
```

## 生成的项目

每个项目包括：

```
generated_project/
├── package.json              # 依赖和脚本
├── tailwind.config.js       # Tailwind 配置
├── postcss.config.js        # PostCSS 配置
├── jest.config.js           # 测试配置
├── .babelrc                 # Babel 配置
├── README.md                # 项目文档
└── src/
    ├── app/
    │   ├── layout.jsx       # 根布局
    │   ├── page.jsx         # 主页面
    │   └── globals.css      # 全局样式
    ├── components/          # React 组件
    └── __tests__/           # 单元测试
```

**命令：**
```bash
npm install          # 安装依赖
npm run dev          # 启动开发服务器（localhost:3000）
npm run build        # 构建生产版本
npm test             # 运行测试
npm run test:watch   # 监视模式
```

## 可用模板

位于 `src/templates/`：

- **simple-hero**：专注于单一价值主张的英雄布局
- **simple-product**：带有功能和定价的产品展示
- **simple-service**：强调能力的服务业务
- **simple-portfolio**：展示项目的作品集
- **simple-contact**：专注于联系的页面

## 执行流程

```
1. 启动（test.py 或手动）
   ↓
2. 设置验证缓存（如需要，自动）
   ↓
3. 启动 MCP 服务器（自动或手动）
   ↓
4. IdeaExpansionCrew：分析 → 需求
   ↓
5. TemplateSelectionCrew：选择 → 复制模板
   ↓
6. ContentCreationCrew：定制 → 更新组件
   ↓
7. 质量保证：构建 → 测试 → 自动修复（最多 5 次重试）
   ↓
8. 归档：打包 → 保存到 test_results/
   ↓
9. 清理：删除 tmp/workdir/
```

## 故障排除

**构建失败：**
- 检查 `validation_results.json` 查看错误
- 系统自动修复大多数常见问题
- 查看 ZIP 存档中的生成文件

**生成错误：**
- 验证 API 密钥
- 检查 `session_info.json`
- 查看结果目录中的错误文件

**验证缓慢：**
- 运行 `python setup_validation_env.py`
- 使用 `--check` 标志验证缓存
- 缓存将时间从分钟级缩短到秒级

## 关键文件

- **test.py** - 批量测试运行器（自动设置）
- **src/orchestrator/orchestrator.py** - 主执行引擎
- **src/tools/mcp_server.py** - MCP 工具服务器
- **setup_validation_env.py** - 验证缓存设置
- **src/crews/** - 专业 AI 智能体团队
- **test_cases/*.json** - 测试用例定义

## 性能

- **无缓存**：每次验证 3-5 分钟
- **有缓存**：每次验证约 30 秒
- **速度提升**：10 倍
- **测试执行**：每个项目约 6-7 分钟（包括 AI 生成）

## 文档

- [CrewAI](https://docs.crewai.com/)
- [Model Context Protocol](https://modelcontextprotocol.io/)
- [Next.js](https://nextjs.org/docs)

