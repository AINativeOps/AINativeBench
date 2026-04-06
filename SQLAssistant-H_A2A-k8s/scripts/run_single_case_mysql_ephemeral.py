#!/usr/bin/env python3
"""
Run one benchmark case against the shared MySQL database in a serial, ephemeral mode.

Workflow:
1. Drop all existing tables in the target MySQL database
2. Import one SQLite case using original table names
3. Run the orchestrator for that case
4. Drop all tables again on exit

This script is intentionally simple to invoke from Kubernetes Jobs.
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pymysql


ROOT = Path(__file__).resolve().parent.parent
TEST_CASES_DIR = ROOT / "test_cases"
DEFAULT_CASE_SPEC_ENV = "CASE_SPEC"


def mysql_config_from_env() -> dict:
    return {
        "host": os.environ.get("MYSQL_HOST", "mysql-service"),
        "port": int(os.environ.get("MYSQL_PORT", "3306")),
        "user": os.environ.get("MYSQL_USER", "sql_user"),
        "password": os.environ.get("MYSQL_PASSWORD", ""),
        "database": os.environ.get("MYSQL_DATABASE", "sql_assistant"),
        "charset": "utf8mb4",
        "cursorclass": pymysql.cursors.DictCursor,
        "autocommit": False,
    }


def quote_mysql_identifier(identifier: str) -> str:
    return f"`{identifier.replace('`', '``')}`"


def quote_sqlite_identifier(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def sqlite_type_to_mysql(sqlite_type: str) -> str:
    normalized = (sqlite_type or "").strip().upper()
    if "INT" in normalized:
        return "BIGINT"
    if any(token in normalized for token in ("REAL", "FLOA", "DOUB")):
        return "DOUBLE"
    if "DECIMAL" in normalized or "NUMERIC" in normalized:
        return "DECIMAL(38, 10)"
    if any(token in normalized for token in ("DATETIME", "TIMESTAMP", "DATE", "TIME")):
        return "TEXT"
    if "BIT" in normalized or "BOOL" in normalized:
        return "BIT"
    if "BLOB" in normalized:
        return "LONGBLOB"
    return "TEXT"


def iter_sqlite_tables(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    return [row[0] for row in rows]


def reset_database(mysql_conn) -> None:
    with mysql_conn.cursor() as cursor:
        cursor.execute("SHOW TABLES")
        existing = [list(row.values())[0] for row in cursor.fetchall()]
        cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
        for table_name in existing:
            cursor.execute(f"DROP TABLE IF EXISTS {quote_mysql_identifier(table_name)}")
        cursor.execute("SET FOREIGN_KEY_CHECKS = 1")
    mysql_conn.commit()


def import_case(case_id: str) -> None:
    sqlite_path = TEST_CASES_DIR / case_id / "database.sqlite"
    if not sqlite_path.exists():
        raise FileNotFoundError(f"Missing SQLite database: {sqlite_path}")

    mysql_conn = pymysql.connect(**mysql_config_from_env())
    sqlite_conn = sqlite3.connect(sqlite_path)
    try:
        reset_database(mysql_conn)
        with mysql_conn.cursor() as cursor:
            for table_name in iter_sqlite_tables(sqlite_conn):
                pragma_rows = sqlite_conn.execute(
                    f"PRAGMA table_info({quote_sqlite_identifier(table_name)})"
                ).fetchall()
                column_defs = []
                primary_keys = []
                column_names = []
                for _, column_name, column_type, notnull, default_value, pk in pragma_rows:
                    column_names.append(column_name)
                    mysql_type = sqlite_type_to_mysql(column_type)
                    null_sql = "NOT NULL" if notnull else "NULL"
                    default_sql = f" DEFAULT {default_value}" if default_value is not None else ""
                    column_defs.append(
                        f"{quote_mysql_identifier(column_name)} {mysql_type} {null_sql}{default_sql}"
                    )
                    if pk:
                        primary_keys.append(quote_mysql_identifier(column_name))
                create_sql = (
                    f"CREATE TABLE {quote_mysql_identifier(table_name)} (\n  "
                    + ",\n  ".join(column_defs)
                    + (",\n  PRIMARY KEY (" + ", ".join(primary_keys) + ")" if primary_keys else "")
                    + "\n) CHARACTER SET utf8mb4"
                )
                cursor.execute(create_sql)

                rows = sqlite_conn.execute(
                    f"SELECT * FROM {quote_sqlite_identifier(table_name)}"
                ).fetchall()
                if rows:
                    placeholders = ", ".join(["%s"] * len(column_names))
                    columns_sql = ", ".join(quote_mysql_identifier(col) for col in column_names)
                    insert_sql = (
                        f"INSERT INTO {quote_mysql_identifier(table_name)} ({columns_sql}) "
                        f"VALUES ({placeholders})"
                    )
                    cursor.executemany(insert_sql, rows)
        mysql_conn.commit()
    finally:
        sqlite_conn.close()
        mysql_conn.close()


def cleanup_database() -> None:
    mysql_conn = pymysql.connect(**mysql_config_from_env())
    try:
        reset_database(mysql_conn)
    finally:
        mysql_conn.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run one case with ephemeral MySQL tables.")
    parser.add_argument("--test-case", help="Case ID such as 001")
    parser.add_argument("--question-index", type=int, default=None)
    parser.add_argument("--all-questions", action="store_true")
    parser.add_argument(
        "--case-spec",
        default=os.environ.get(DEFAULT_CASE_SPEC_ENV),
        help="Single env-style selector. '001' means all questions, '001:0' means question 0 only.",
    )
    return parser.parse_args()


def resolve_case_selection(args: argparse.Namespace) -> tuple[str, bool, int | None]:
    if args.case_spec:
        if ":" in args.case_spec:
            case_id, question_index_str = args.case_spec.split(":", 1)
            return case_id, False, int(question_index_str)
        return args.case_spec, True, None

    if not args.test_case:
        raise ValueError(
            "Either --test-case or CASE_SPEC/--case-spec must be provided"
        )
    return args.test_case, args.all_questions, args.question_index


def main() -> int:
    args = parse_args()
    test_case_id, run_all_questions, question_index = resolve_case_selection(args)
    try:
        import_case(test_case_id)
        print(f"[Import] Case {test_case_id} imported into MySQL with original table names")

        orchestrator_cmd = [
            sys.executable,
            "src/orchestrator/orchestrator.py",
            "--test-case",
            test_case_id,
        ]
        if run_all_questions:
            orchestrator_cmd.append("--all-questions")
        else:
            orchestrator_cmd.extend(["--question-index", str(question_index or 0)])

        result = subprocess.run(orchestrator_cmd, cwd=ROOT)
        return result.returncode
    finally:
        cleanup_database()
        print("[Cleanup] Target MySQL database cleared")


if __name__ == "__main__":
    raise SystemExit(main())
