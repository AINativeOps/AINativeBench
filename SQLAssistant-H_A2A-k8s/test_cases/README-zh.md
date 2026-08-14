# SQLAssistant-H_A2A

本目录包含用于评估 SQL 助手系统的测试用例。每个测试用例代表一个自然语言到 SQL 查询的场景,配有相应的数据库模式。

## 测试用例格式

所有测试用例组织在编号目录(001-100)中,每个目录包含三个标准化文件:包含问题规格的 JSON 文件、用于创建数据库的 Python 脚本以及 SQLite 数据库文件。

### 目录结构

```
SQLAssistant-H_A2A/
├── questions.json
├── create_db.py
└── database.sqlite
```

### 文件规格说明

#### questions.json

JSON 文件使用以下模式定义测试用例元数据和自然语言问题:

```json
{
    "test_case_name": "string",
    "description": "string",
    "questions": [
        {
            "id": "integer",
            "question": "string",
            "category": "string",
            "difficulty": "string"
        }
    ]
}
```

**字段规格:**

- **test_case_name**
  - 类型: 字符串
  - 必需: 是
  - 用途: 测试用例的唯一标识符
  - 格式: 基于模式的命名,遵循 `{原始表名}_{测试编号}` 模式
  - 内容: 标识源数据库模式和测试用例序列

- **description**
  - 类型: 字符串
  - 必需: 是
  - 用途: 提供数据库模式的上下文信息
  - 内容: 数据库中包含的表的简要描述,通常格式为 "Database with tables from {模式名称} schema"

- **questions**
  - 类型: 对象数组
  - 必需: 是
  - 用途: 包含一个或多个需要转换为 SQL 的自然语言查询
  - 内容: 每个问题对象包含:
    - **id**: 标识测试用例内问题的整数
    - **question**: 需要翻译为 SQL 的自然语言查询
    - **category**: SQL 操作类型的分类(例如:"Multi-Table Join"、"Filtering/Selection"、"Aggregation"、"Subquery")
    - **difficulty**: 查询的复杂度级别("Easy"、"Medium"、"Hard")

#### create_db.py

为测试用例生成 SQLite 数据库的 Python 脚本。该脚本遵循标准化模板:

- 删除任何现有的数据库文件
- 创建名为 `database.sqlite` 的新 SQLite 数据库
- 执行 CREATE TABLE 语句定义数据库模式
- 报告创建的表数量

**用途**: 确保可重现的数据库创建,并通过可执行代码提供模式信息。

#### database.sqlite

包含模式定义的表的 SQLite 数据库文件。数据库可能为空或包含最少的数据,因为主要评估重点是从自然语言问题正确生成 SQL 查询。

**用途**: 作为 SQL 查询执行和验证的目标数据库环境。

## 数据来源和采集方式

本目录中的测试用例源自 Hugging Face 上的 **zsql-sqlite-dpo** 数据集。数据集采集流程:

- **源数据集**: [zerolink/zsql-sqlite-dpo](https://huggingface.co/datasets/zerolink/zsql-sqlite-dpo) - 包含 SQLite 模式的自然语言到 SQL 示例的精选集合
- **采样方法**: 从源数据集中随机选择 100 个条目
- **数据提取**: 手工提取和转换适当的字段以符合标准化格式
- **字段映射**: 处理原始数据集条目以提取:
  - 数据库模式信息(表名和列定义)
  - 自然语言问题
  - 问题元数据(类别和难度分类)
  
此方法确保了数据库模式、查询类型和复杂度级别的多样性,同时保持一致的结构以进行系统评估。

## 文件组织

测试用例目录遵循数字命名约定:

- **模式**: `{编号}/`
- **范围**: 001 到 100
- **示例**: `001/`、`050/`、`100/`

每个目录使用零填充的三位数字标识符进行顺序编号,以保持一致的排序和便于参考。

## 使用说明

测试用例旨在评估 SQL 助手的以下能力:

1. 解析和理解自然语言问题
2. 分析数据库模式
3. 生成语法和语义正确的 SQL 查询
4. 处理各种 SQL 操作(连接、过滤、聚合、子查询)
5. 适应不同的复杂度级别

每个测试用例提供一个隔离的环境,包含特定的数据库模式和相应的自然语言问题,能够系统地评估系统的查询生成能力。

## 执行轨迹

当系统正确执行时,会生成详细的执行轨迹,显示代理工作流程、工具使用情况和任务完成指标。

![执行轨迹示例](./trace_demo.png)
