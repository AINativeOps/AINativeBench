# SQLAssistant-H_A2A

This directory contains test cases for evaluating the SQL assistant system. Each test case represents a natural language to SQL query scenario with a corresponding database schema.

## Test Case Format

All test cases are organized in numbered directories (001-100), each containing three standardized files: a JSON file with question specifications, a Python script to create the database, and the SQLite database file itself.

### Directory Structure

```
SQLAssistant-H_A2A/
├── questions.json
├── create_db.py
└── database.sqlite
```

### File Specifications

#### questions.json

The JSON file defines the test case metadata and natural language questions using the following schema:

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

**Field Specifications:**

- **test_case_name**
  - Type: String
  - Required: Yes
  - Purpose: Unique identifier for the test case
  - Format: Schema-based naming following the pattern `{original_table_name}_{test_number}`
  - Content: Identifies the source database schema and test case sequence

- **description**
  - Type: String
  - Required: Yes
  - Purpose: Provides context about the database schema
  - Content: Brief description of the tables included in the database, typically formatted as "Database with tables from {schema_name} schema"

- **questions**
  - Type: Array of Objects
  - Required: Yes
  - Purpose: Contains one or more natural language queries to be converted to SQL
  - Content: Each question object contains:
    - **id**: Integer identifying the question within the test case
    - **question**: Natural language query that needs to be translated to SQL
    - **category**: Classification of SQL operation type (e.g., "Multi-Table Join", "Filtering/Selection", "Aggregation", "Subquery")
    - **difficulty**: Complexity level of the query ("Easy", "Medium", "Hard")

#### create_db.py

Python script that generates the SQLite database for the test case. The script follows a standardized template:

- Removes any existing database file
- Creates a new SQLite database named `database.sqlite`
- Executes CREATE TABLE statements to define the database schema
- Reports the number of tables created

**Purpose**: Ensures reproducible database creation and provides schema information through executable code.

#### database.sqlite

SQLite database file containing the tables defined by the schema. The database may be empty or contain minimal data, as the primary evaluation focus is on correct SQL query generation from natural language questions.

**Purpose**: Serves as the target database environment for SQL query execution and validation.

## Data Source and Collection

The test cases in this directory are derived from the **zsql-sqlite-dpo** dataset available on Hugging Face. The dataset collection process:

- **Source Dataset**: [zerolink/zsql-sqlite-dpo](https://huggingface.co/datasets/zerolink/zsql-sqlite-dpo) - a curated collection of natural language to SQL examples with SQLite schemas
- **Sampling Method**: Random selection of 100 entries from the source dataset
- **Data Extraction**: Manual extraction and transformation of appropriate fields to conform to the standardized format
- **Field Mapping**: Original dataset entries were processed to extract:
  - Database schema information (table names and column definitions)
  - Natural language questions
  - Question metadata (category and difficulty classification)
  
This methodology ensures diversity in database schemas, query types, and complexity levels while maintaining consistent structure for systematic evaluation.

## File Organization

Test case directories follow a numerical naming convention:

- **Pattern**: `{number}/`
- **Range**: 001 to 100
- **Example**: `001/`, `050/`, `100/`

Each directory is sequentially numbered with zero-padded three-digit identifiers for consistent ordering and easy reference.

## Usage

Test cases are designed to evaluate the SQL assistant's ability to:

1. Parse and understand natural language questions
2. Analyze database schemas
3. Generate syntactically and semantically correct SQL queries
4. Handle various SQL operations (joins, filtering, aggregation, subqueries)
5. Adapt to different complexity levels

Each test case provides an isolated environment with a specific database schema and corresponding natural language questions, enabling systematic assessment of the system's query generation capabilities.

## Execution Trace

When the system executes correctly, detailed execution traces are generated showing agent workflows, tool usage, and task completion metrics.

![Execution Trace Demo](./trace_demo.png)
