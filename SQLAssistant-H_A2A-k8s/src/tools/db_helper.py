"""
Database Helper Functions

This module contains:
1. Configuration management (database path/MySQL connection)
2. Utility functions (SQL cleaning)
3. Legacy functions for backward compatibility
4. MySQL support for Kubernetes deployment
"""

import os
import sqlite3
import pandas as pd
import re
from typing import Optional, Dict, Any
import urllib.parse

# Export all helper functions
__all__ = [
    'set_database_path',
    'get_database_path',
    'get_db_config',
    'get_connection',
    'clean_sql_query',
    'run_query',
    'get_db_schema',
    'get_structured_schema',
]


# ============================================================================
# Configuration Management
# ============================================================================

# Global variable to store current database path (set by main.py)
_CURRENT_DB_PATH = None

# Environment variable name for database path (for MCP cross-process communication)
_DB_PATH_ENV_VAR = "SQL_ASSISTANT_DB_PATH"

# Database type: 'sqlite' or 'mysql'
_DB_TYPE_ENV_VAR = "DB_TYPE"


def get_db_type() -> str:
    """Get the database type from environment variable (default: sqlite)."""
    return os.environ.get(_DB_TYPE_ENV_VAR, "sqlite").lower()


def get_db_config() -> Dict[str, Any]:
    """
    Get database configuration based on DB_TYPE environment variable.

    For MySQL, reads from MYSQL_* environment variables.
    For SQLite, reads from SQL_ASSISTANT_DB_PATH.
    """
    db_type = get_db_type()

    if db_type == "mysql":
        return {
            "type": "mysql",
            "host": os.environ.get("MYSQL_HOST", "mysql-service"),
            "port": int(os.environ.get("MYSQL_PORT", "3306")),
            "database": os.environ.get("MYSQL_DATABASE", "sql_assistant"),
            "user": os.environ.get("MYSQL_USER", "sql_user"),
            "password": os.environ.get("MYSQL_PASSWORD", ""),
        }
    else:
        # SQLite
        return {
            "type": "sqlite",
            "path": get_database_path(),
        }


def set_database_path(db_path: str):
    """
    Set the current database path for tools to use.

    This function sets both the global variable (for same-process access)
    and an environment variable (for cross-process MCP access).
    """
    global _CURRENT_DB_PATH
    _CURRENT_DB_PATH = db_path
    # Set environment variable for MCP server process to access
    os.environ[_DB_PATH_ENV_VAR] = db_path


def get_database_path() -> str:
    """
    Get the current database path.

    Checks multiple sources in order:
    1. Global variable (same-process access)
    2. Environment variable (cross-process MCP access)
    3. .env file (for MCP server running in separate terminal)
    4. Default relative path (fallback for development)

    This allows the function to work in multiple contexts.
    """
    global _CURRENT_DB_PATH

    # 1. Check global variable (same-process access)
    if _CURRENT_DB_PATH is not None:
        return _CURRENT_DB_PATH

    # 2. Check environment variable (cross-process MCP access)
    db_path = os.environ.get(_DB_PATH_ENV_VAR)
    if db_path is not None:
        return db_path

    # 3. Try to load from .env file (for MCP server in separate terminal)
    try:
        from dotenv import load_dotenv
        load_dotenv(override=True)
        db_path = os.environ.get(_DB_PATH_ENV_VAR)
        if db_path is not None:
            return db_path
    except:
        pass

    # 4. If all else fails, raise error
    raise ValueError(
        "Database path not set. Please ensure:\n"
        "  1. main.py calls set_database_path() before workflow execution, OR\n"
        "  2. SQL_ASSISTANT_DB_PATH environment variable is set, OR\n"
        f"  3. {_DB_PATH_ENV_VAR} is defined in .env file"
    )


def get_connection():
    """
    Get a database connection based on the configured database type.

    Returns:
        sqlite3.Connection or pymysql.connect: Database connection

    Raises:
        ValueError: If database configuration is invalid
    """
    db_type = get_db_type()

    if db_type == "mysql":
        import pymysql
        config = get_db_config()
        try:
            conn = pymysql.connect(
                host=config["host"],
                port=config["port"],
                user=config["user"],
                password=config["password"],
                database=config["database"],
                charset="utf8mb4",
                cursorclass=pymysql.cursors.DictCursor,
            )
            return conn
        except Exception as e:
            raise ValueError(f"Failed to connect to MySQL: {e}")
    else:
        # SQLite
        db_path = get_database_path()
        return sqlite3.connect(db_path)


# ============================================================================
# Utility Functions
# ============================================================================

def clean_sql_query(query: str) -> str:
    """
    Clean SQL query by removing markdown code block markers, Pydantic object formatting, and extra whitespace.

    Parameters:
    - query: Raw SQL query string that may contain markdown markers or Pydantic object representation

    Returns:
    - Cleaned SQL query string ready for execution
    """
    if not query:
        return query

    # Remove Pydantic object field representation (e.g., "reviewed_sqlquery='SELECT...'")
    # Match patterns like: field_name='...' or field_name="..."
    pydantic_pattern = r"(?:reviewed_sqlquery|sqlquery)\s*=\s*['\"](.+?)['\"]"
    pydantic_match = re.search(pydantic_pattern, query, flags=re.DOTALL)
    if pydantic_match:
        query = pydantic_match.group(1)

    # Remove markdown code block markers
    query = re.sub(r"^```sql\s*", "", query, flags=re.MULTILINE)
    query = re.sub(r"^```\s*$", "", query, flags=re.MULTILINE)
    query = re.sub(r"```sql", "", query)
    query = re.sub(r"```", "", query)

    # Remove extra whitespace and normalize
    query = query.strip()

    return query


# ============================================================================
# Legacy Functions (for backward compatibility)
# ============================================================================

def run_query(query, db_path=None):
    """
    Execute a SQL query against the specified database.

    LEGACY: Use the @tool decorated run_sql_query() instead for agent usage.
    This function is kept for direct programmatic access.

    Args:
        query: SQL query string
        db_path: For SQLite, path to database file. For MySQL, this is ignored.

    Returns:
        str: Query results as string or error message
    """
    try:
        # Clean the query to remove any markdown formatting
        cleaned_query = clean_sql_query(query)

        db_type = get_db_type()
        conn = get_connection()

        if db_type == "mysql":
            # For MySQL, use DictCursor and convert to DataFrame
            try:
                df = pd.read_sql_query(cleaned_query, conn)
                conn.close()
                return df.head().to_string(index=False)
            except Exception as e:
                conn.close()
                raise e
        else:
            # SQLite
            df = pd.read_sql_query(cleaned_query, conn)
            conn.close()
            return df.head().to_string(index=False)
    except Exception as e:
        return f"Query failed: Execution failed on sql '{cleaned_query}': {e}"


def get_db_schema(db_path=None):
    """
    Legacy function for backward compatibility.
    Returns basic CREATE TABLE statements or table information.

    LEGACY: Use the @tool decorated get_database_schema() instead for agent usage.

    Args:
        db_path: For SQLite, path to database file. For MySQL, this is ignored.

    Returns:
        str: Database schema information
    """
    db_type = get_db_type()
    conn = get_connection()

    try:
        if db_type == "mysql":
            # MySQL schema retrieval
            cursor = conn.cursor()
            schema = ""

            # Get all tables
            cursor.execute("SHOW TABLES")
            tables = cursor.fetchall()

            for table_dict in tables:
                table_name = list(table_dict.values())[0]
                schema += f"-- Table: {table_name}\n"

                # Get column information
                cursor.execute(f"DESCRIBE `{table_name}`")
                columns = cursor.fetchall()

                col_defs = []
                for col in columns:
                    col_name = col['Field']
                    col_type = col['Type']
                    null = 'NULL' if col['Null'] == 'YES' else 'NOT NULL'
                    key = col['Key']
                    default = f"DEFAULT {col['Default']}" if col['Default'] is not None else ""
                    extra = col['Extra']

                    col_def = f"  {col_name} {col_type} {null} {default} {extra}".strip()
                    col_defs.append(col_def)

                    if key == 'PRI':
                        col_defs[-1] += " PRIMARY KEY"

                schema += f"CREATE TABLE {table_name} (\n"
                schema += ",\n".join(col_defs)
                schema += "\n);\n\n"

            cursor.close()
            return schema
        else:
            # SQLite schema retrieval
            cursor = conn.cursor()
            schema = ""
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
            tables = cursor.fetchall()
            for (table_name,) in tables:
                cursor.execute(
                    f"SELECT sql FROM sqlite_master WHERE type='table' AND name='{table_name}';"
                )
                create_stmt = cursor.fetchone()[0]
                schema += create_stmt + ";\n\n"
            return schema
    finally:
        conn.close()


def get_structured_schema(db_path=None):
    """
    Get a user-friendly structured schema representation.
    Returns a simple list of tables and their columns.

    LEGACY: This provides a concise view, but consider using
    the @tool decorated get_database_schema() for richer information.

    Args:
        db_path: For SQLite, path to database file. For MySQL, this is ignored.

    Returns:
        str: Structured schema information
    """
    db_type = get_db_type()
    conn = get_connection()

    try:
        lines = ["Available tables and columns:"]

        if db_type == "mysql":
            # MySQL structured schema
            cursor = conn.cursor()
            cursor.execute("SHOW TABLES")
            tables = cursor.fetchall()

            for table_dict in tables:
                table_name = list(table_dict.values())[0]
                cursor.execute(f"DESCRIBE `{table_name}`")
                columns = cursor.fetchall()
                col_names = [col['Field'] for col in columns]
                col_types = [f"{col['Field']}({col['Type']})" for col in columns]
                lines.append(f"- {table_name}: {', '.join(col_types)}")

            cursor.close()
        else:
            # SQLite structured schema
            cursor = conn.cursor()
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
            tables = cursor.fetchall()
            for (table_name,) in tables:
                cursor.execute(f"PRAGMA table_info({table_name})")
                columns = [row[1] for row in cursor.fetchall()]
                lines.append(f"- {table_name}: {', '.join(columns)}")

        return "\n".join(lines)
    finally:
        conn.close()


if __name__ == "__main__":
    print("Database helper module. Contains configuration and utility functions.")
