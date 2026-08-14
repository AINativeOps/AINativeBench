# RecruitmentAssistant-H_A2A

本目录包含用于评估智能招聘平台系统的测试用例。每个测试用例代表一个招聘场景，由职位发布和候选人池组成。

## 测试用例格式

所有测试用例以目录形式存储，包含两个遵循标准化模式的JSON文件。

### 目录结构

```
RecruitmentAssistant-H_A2A/
├── job.json          # 职位发布和要求
└── candidates.json   # 候选人档案池
```

### 文件命名规范

- **模式**: `case_{编号}/`
- **范围**: 001 到 100
- **示例**: `case_001/`、`case_050/`、`case_100/`

## 模式规范

### job.json 模式

`job.json` 文件定义职位发布详情和要求。

```json
{
    "job_title": "string",
    "company_name": "string",
    "industry": "string",
    "description": "string",
    "technical_requirements": ["string"],
    "experience_requirements": ["string"],
    "key_skills": "string",
    "experience_level": "string",
    "salary_range": "string",
    "location": "string",
    "team_size": "integer",
    "growth_opportunities": ["string"]
}
```

#### 字段规范

**job_title**
- **类型**: 字符串
- **必填**: 是
- **用途**: 标识招聘职位
- **内容**: 职位名称，包括资深级别（如"高级全栈开发工程师"、"AI/ML工程师"）

**company_name**
- **类型**: 字符串
- **必填**: 是
- **用途**: 标识招聘组织
- **内容**: 公司名称或组织标识

**industry**
- **类型**: 字符串
- **必填**: 是
- **用途**: 提供业务领域背景
- **内容**: 行业分类（如"企业软件与云服务"、"云基础设施与DevOps"）

**description**
- **类型**: 字符串
- **必填**: 是
- **用途**: 提供详细的工作背景和职责
- **内容**: 全面的职位描述，包括角色概述、团队背景和影响范围

**technical_requirements**
- **类型**: 字符串数组
- **必填**: 是
- **用途**: 指定所需的技术技能和技术
- **内容**: 职位所需的编程语言、框架、工具和平台列表

**experience_requirements**
- **类型**: 字符串数组
- **必填**: 是
- **用途**: 定义经验和软技能要求
- **内容**: 工作年限、领域知识、方法论和行为能力

**key_skills**
- **类型**: 字符串
- **必填**: 是
- **用途**: 总结核心能力供快速参考
- **内容**: 4-8个主要技术或技能的逗号分隔列表

**experience_level**
- **类型**: 字符串
- **必填**: 是
- **用途**: 指示资深级别
- **内容**: 标准化级别指定（如"初级"、"中级"、"高级"、"资深"、"首席"）

**salary_range**（可选）
- **类型**: 字符串
- **必填**: 否
- **用途**: 提供薪酬信息
- **内容**: 美元薪资范围格式（如"$140,000-180,000 USD"）

**location**（可选）
- **类型**: 字符串
- **必填**: 否
- **用途**: 指定工作地点和远程政策
- **内容**: 地理位置和远程工作安排（如"旧金山，加州/远程"）

**team_size**（可选）
- **类型**: 整数
- **必填**: 否
- **用途**: 提供团队背景
- **内容**: 团队成员数量

**growth_opportunities**（可选）
- **类型**: 字符串数组
- **必填**: 否
- **用途**: 列出职业发展机会
- **内容**: 可获得的专业成长和学习机会

### candidates.json 模式

`candidates.json` 文件包含用于匹配评估的候选人档案池。

```json
{
    "candidates": [
        {
            "name": "string",
            "email": "string",
            "phone": "string",
            "location": "string",
            "current_position": "string",
            "current_company": "string",
            "experience_years": "number",
            "education": {
                "degree": "string",
                "major": "string",
                "university": "string"
            },
            "technical_skills": ["string"],
            "project_experience": [
                {
                    "project_name": "string",
                    "role": "string",
                    "duration": "string",
                    "technologies": ["string"],
                    "description": "string"
                }
            ]
        }
    ]
}
```

#### 字段规范

**candidates**
- **类型**: 对象数组
- **必填**: 是
- **用途**: 包含候选人档案池
- **内容**: 候选人对象数组（至少1名候选人）

#### 候选人对象字段

**name**
- **类型**: 字符串
- **必填**: 是
- **用途**: 标识候选人
- **内容**: 候选人全名

**email**
- **类型**: 字符串
- **必填**: 是
- **用途**: 联系信息
- **内容**: 标准格式的电子邮件地址

**phone**
- **类型**: 字符串
- **必填**: 是
- **用途**: 联系信息
- **内容**: 带国家代码的电话号码

**location**
- **类型**: 字符串
- **必填**: 是
- **用途**: 用于角色匹配的地理信息
- **内容**: 当前城市和国家/地区

**current_position**
- **类型**: 字符串
- **必填**: 是
- **用途**: 当前角色背景
- **内容**: 当前职位名称

**current_company**
- **类型**: 字符串
- **必填**: 是
- **用途**: 就业背景
- **内容**: 当前雇主名称

**experience_years**
- **类型**: 数字（整数或浮点数）
- **必填**: 是
- **用途**: 量化专业经验
- **内容**: 总工作年限（支持部分年份的小数值）

**education**
- **类型**: 对象
- **必填**: 是
- **用途**: 教育背景
- **内容**: 包含三个必填字段：
  - `degree`: 获得的最高学位（如"学士"、"硕士"、"博士"）
  - `major`: 学习领域（如"计算机科学"、"数据科学"）
  - `university`: 教育机构名称

**technical_skills**
- **类型**: 字符串数组
- **必填**: 是
- **用途**: 列出候选人的技术能力
- **内容**: 编程语言、框架、工具和平台

**project_experience**
- **类型**: 对象数组
- **必填**: 是
- **用途**: 展示实际经验和成就
- **内容**: 项目对象数组，每个包含：
  - `project_name`: 项目标题或标识
  - `role`: 候选人在项目中的角色
  - `duration`: 项目时长（以年或描述性格式表示）
  - `technologies`: 使用的技术数组
  - `description`: 详细的项目描述，包括影响和成就

## 数据来源和采集

本目录中的测试用例源自Hugging Face上的**简历评分详情数据集**：

**来源**: [netsol/resume-score-details](https://huggingface.co/datasets/netsol/resume-score-details)

### 采集方法

1. **源数据集**: 从netsol/resume-score-details数据集中提取多个条目，该数据集包含简历和职位发布信息
2. **数据转换**: 选定的条目经过手工重新格式化，以符合上述标准化的双文件模式（job.json和candidates.json）
3. **字段映射**: 原始数据集字段被映射和重组为所需格式：
   - 职位相关字段被整合到job.json结构中
   - 简历/候选人字段被转换为candidates.json格式
4. **数据增强**: 通过随机抽样并将候选人档案与不同职位发布重新组合，创建了额外的测试用例，以形成多样化的匹配场景
5. **质量控制**: 人工审查和调整确保了数据的一致性、完整性和格式合规性

该方法生成具有真实职位要求和候选人档案的测试用例，同时保持系统化结构以用于评估目的。

## 文件组织

每个测试用例目录包含两个JSON文件：
- `job.json`: 单个职位发布及要求
- `candidates.json`: 候选人档案池（通常每个测试用例3-5名候选人）

每个测试用例中的候选人池包括与职位要求匹配程度不同的档案，使系统能够评估匹配和排序能力。

## 使用方法

测试用例通过`test_case_loader.py`工具以编程方式加载，该工具验证结构、解析JSON内容，并为系统评估提供统一的测试数据访问。

## 执行追踪

系统正确执行时，会生成详细的执行追踪信息，显示智能体工作流程、工具使用情况和任务完成指标。

![执行追踪示例](trace_demo.png)
