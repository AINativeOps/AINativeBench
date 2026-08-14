# RecruitmentAssistant-H_A2A

This directory contains test cases for evaluating the intelligent recruitment platform system. Each test case represents a recruitment scenario consisting of a job posting and a candidate pool.

## Test Case Format

All test cases are stored as directories containing two JSON files following a standardized schema.

### Directory Structure

```
RecruitmentAssistant-H_A2A/
├── job.json          # Job posting and requirements
└── candidates.json   # Candidate profile pool
```

### File Naming Convention

- **Pattern**: `case_{number}/`
- **Range**: 001 to 100
- **Example**: `case_001/`, `case_050/`, `case_100/`

## Schema Specifications

### job.json Schema

The `job.json` file defines job posting details and requirements.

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

#### Field Specifications

**job_title**
- **Type**: String
- **Required**: Yes
- **Purpose**: Identifies the position being recruited
- **Content**: Job title including seniority level (e.g., "Senior Full Stack Developer", "AI/ML Engineer")

**company_name**
- **Type**: String
- **Required**: Yes
- **Purpose**: Identifies the hiring organization
- **Content**: Company name or organization identifier

**industry**
- **Type**: String
- **Required**: Yes
- **Purpose**: Provides business sector context
- **Content**: Industry classification (e.g., "Enterprise Software & Cloud Services", "Cloud Infrastructure & DevOps")

**description**
- **Type**: String
- **Required**: Yes
- **Purpose**: Provides detailed job context and responsibilities
- **Content**: Comprehensive job description including role overview, team context, and impact scope

**technical_requirements**
- **Type**: Array of Strings
- **Required**: Yes
- **Purpose**: Specifies required technical skills and technologies
- **Content**: List of programming languages, frameworks, tools, and platforms required for the position

**experience_requirements**
- **Type**: Array of Strings
- **Required**: Yes
- **Purpose**: Defines experience and soft skill requirements
- **Content**: Years of experience, domain knowledge, methodologies, and behavioral competencies

**key_skills**
- **Type**: String
- **Required**: Yes
- **Purpose**: Summarizes core competencies for quick reference
- **Content**: Comma-separated list of 4-8 primary technologies or skills

**experience_level**
- **Type**: String
- **Required**: Yes
- **Purpose**: Indicates seniority level
- **Content**: Standardized level designation (e.g., "Junior", "Mid-Level", "Senior", "Staff", "Principal")

**salary_range** (Optional)
- **Type**: String
- **Required**: No
- **Purpose**: Provides compensation information
- **Content**: Salary range in USD format (e.g., "$140,000-180,000 USD")

**location** (Optional)
- **Type**: String
- **Required**: No
- **Purpose**: Specifies work location and remote policy
- **Content**: Geographic location and remote work arrangement (e.g., "San Francisco, CA / Remote")

**team_size** (Optional)
- **Type**: Integer
- **Required**: No
- **Purpose**: Provides team context
- **Content**: Number of team members

**growth_opportunities** (Optional)
- **Type**: Array of Strings
- **Required**: No
- **Purpose**: Lists career development opportunities
- **Content**: Professional growth and learning opportunities available

### candidates.json Schema

The `candidates.json` file contains a pool of candidate profiles for matching evaluation.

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

#### Field Specifications

**candidates**
- **Type**: Array of Objects
- **Required**: Yes
- **Purpose**: Contains candidate profile pool
- **Content**: Array of candidate objects (minimum 1 candidate)

#### Candidate Object Fields

**name**
- **Type**: String
- **Required**: Yes
- **Purpose**: Identifies the candidate
- **Content**: Full name of the candidate

**email**
- **Type**: String
- **Required**: Yes
- **Purpose**: Contact information
- **Content**: Email address in standard format

**phone**
- **Type**: String
- **Required**: Yes
- **Purpose**: Contact information
- **Content**: Phone number with country code

**location**
- **Type**: String
- **Required**: Yes
- **Purpose**: Geographic information for role matching
- **Content**: Current city and country/region

**current_position**
- **Type**: String
- **Required**: Yes
- **Purpose**: Current role context
- **Content**: Current job title

**current_company**
- **Type**: String
- **Required**: Yes
- **Purpose**: Employment context
- **Content**: Current employer name

**experience_years**
- **Type**: Number (integer or float)
- **Required**: Yes
- **Purpose**: Quantifies professional experience
- **Content**: Total years of professional experience (supports decimal values for partial years)

**education**
- **Type**: Object
- **Required**: Yes
- **Purpose**: Educational background
- **Content**: Contains three required fields:
  - `degree`: Highest degree obtained (e.g., "Bachelor's", "Master's", "Ph.D.")
  - `major`: Field of study (e.g., "Computer Science", "Data Science")
  - `university`: Name of the educational institution

**technical_skills**
- **Type**: Array of Strings
- **Required**: Yes
- **Purpose**: Lists candidate's technical competencies
- **Content**: Programming languages, frameworks, tools, and platforms

**project_experience**
- **Type**: Array of Objects
- **Required**: Yes
- **Purpose**: Demonstrates practical experience and achievements
- **Content**: Array of project objects, each containing:
  - `project_name`: Project title or identifier
  - `role`: Candidate's role in the project
  - `duration`: Time spent on the project (in years or descriptive format)
  - `technologies`: Array of technologies used
  - `description`: Detailed project description including impact and achievements

## Data Source and Collection

The test cases in this directory are derived from the **Resume Score Details Dataset** available on Hugging Face:

**Source**: [netsol/resume-score-details](https://huggingface.co/datasets/netsol/resume-score-details)

### Collection Methodology

1. **Source Dataset**: Multiple entries were extracted from the netsol/resume-score-details dataset, which contains resume and job posting information
2. **Data Transformation**: Selected entries underwent manual reformatting to conform to the standardized two-file schema (job.json and candidates.json) described above
3. **Field Mapping**: Original dataset fields were mapped and restructured into the required format:
   - Job-related fields were consolidated into job.json structure
   - Resume/candidate fields were transformed into candidates.json format
4. **Augmentation**: Additional test cases were created through random sampling and recombination of candidate profiles with different job postings to create diverse matching scenarios
5. **Quality Control**: Manual review and adjustment ensured data consistency, completeness, and format compliance

This methodology produces test cases with realistic job requirements and candidate profiles while maintaining systematic structure for evaluation purposes.

## File Organization

Each test case directory contains exactly two JSON files:
- `job.json`: Single job posting with requirements
- `candidates.json`: Pool of candidate profiles (typically 3-5 candidates per test case)

The candidate pool in each test case includes profiles with varying levels of fit to the job requirements, enabling evaluation of the system's matching and ranking capabilities.

## Usage

Test cases are loaded programmatically using the `test_case_loader.py` utility, which validates structure, parses JSON content, and provides unified access to test data for system evaluation.

## Execution Trace

When the system executes correctly, detailed execution traces are generated showing agent workflows, tool usage, and task completion metrics.

![Execution Trace Demo](trace_demo.png)
