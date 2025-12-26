#!/usr/bin/env python
"""
SQL Assistant Orchestrator - Complete Entry Point

This module combines:
1. SQLAssistantOrchestrator class for managing multiple crews
2. Complete workflow execution logic
3. CLI interface and test management
4. Result logging and tracing functionality

This is the main entry point for the SQL Assistant application.
"""

import sys
import os
from pathlib import Path
from typing import Optional
import json
import argparse
import datetime
import time

# Add src directory to Python path if not already there
current_dir = Path(__file__).parent.parent.parent
if str(current_dir) not in sys.path:
    sys.path.insert(0, str(current_dir))

from crewai import Crew, Task
from dotenv import load_dotenv

# Langfuse imports for tracing
from langfuse import Langfuse, get_client
from openinference.instrumentation.crewai import CrewAIInstrumentor
from openinference.instrumentation.litellm import LiteLLMInstrumentor

from crews.sql_generation import SQLGenerationCrew
from crews.compliance_checker import ComplianceCheckerCrew
from crews.result_interpreter import ResultInterpreterCrew
from shared import create_llm, create_mcp_adapter
from tools.db_helper import (
    get_db_schema,
    run_query,
    clean_sql_query,
    set_database_path,
)

# Import scoring system
try:
    # Try to import from project root
    sys.path.insert(0, str(current_dir))
    from scoring import add_score_to_result
except ImportError:
    # Fallback: scoring not available
    add_score_to_result = None

# Load environment variables
load_dotenv()

# Initialize Langfuse client
langfuse = Langfuse(
    secret_key=os.environ.get("LANGFUSE_SECRET_KEY"),
    public_key=os.environ.get("LANGFUSE_PUBLIC_KEY"),
    host=os.environ.get("LANGFUSE_HOST", "http://localhost:3000"),
)

# Enable automatic instrumentation
CrewAIInstrumentor().instrument(skip_dep_check=True)
LiteLLMInstrumentor().instrument()

# Test cases base directory
TEST_CASES_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "test_cases"
)


class SQLAssistantOrchestrator:
    """
    Orchestrator for SQL Assistant workflow coordinating multiple crews.

    This class maintains backward compatibility with the original SQLAssistantCrew
    by providing the same interface while internally using specialized crew instances.
    """

    def __init__(self, llm=None):
        """
        Initialize the SQL Assistant Orchestrator.

        Args:
            llm: Optional custom LLM instance. If not provided, uses default OpenAI configuration.
        """
        load_dotenv(override=True)
        
        # Initialize shared LLM and MCP adapter using factory functions
        self.default_llm = create_llm(llm)
        self.mcp_adapter = create_mcp_adapter()

        # Initialize 3 specialized crews with shared resources
        self.sql_generation_crew = SQLGenerationCrew(
            llm=self.default_llm, mcp_adapter=self.mcp_adapter
        )
        self.compliance_checker_crew = ComplianceCheckerCrew(llm=self.default_llm)
        self.result_interpreter_crew = ResultInterpreterCrew(
            llm=self.default_llm, mcp_adapter=self.mcp_adapter
        )

    def sql_generator_agent(self):
        """Get the SQL generator agent for backward compatibility."""
        return self.sql_generation_crew.sql_generator_agent()

    def sql_reviewer_agent(self):
        """Get the SQL reviewer agent for backward compatibility."""
        return self.sql_generation_crew.sql_reviewer_agent()

    def query_generator_agent(self):
        """Get the query generator agent (alias for backward compatibility)."""
        return self.sql_generation_crew.sql_generator_agent()

    def query_reviewer_agent(self):
        """Get the query reviewer agent (alias for backward compatibility)."""
        return self.sql_generation_crew.sql_reviewer_agent()

    def compliance_checker_agent(self):
        """Get the compliance checker agent for backward compatibility."""
        return self.compliance_checker_crew.compliance_checker_agent()

    def result_interpreter_agent(self):
        """Get the result interpreter agent for backward compatibility."""
        return self.result_interpreter_crew.result_interpreter_agent()

    def stop(self) -> None:
        """
        Clean up all crew connections when execution finishes.
        This method should be called after workflow execution completes.
        """
        try:
            self.sql_generation_crew.stop()
            self.result_interpreter_crew.stop()

            # Also stop the shared MCP adapter
            if hasattr(self, "mcp_adapter") and self.mcp_adapter:
                self.mcp_adapter.stop()
        except Exception:
            pass


# Maintain backward compatibility with original import
SQLAssistantCrew = SQLAssistantOrchestrator


def save_execution_info(
    execution_folder, start_time, end_time, result, error=None, trace_id=None, retry_count=0
):
    """Save execution information including trace ID and retry count."""
    execution_info = {
        "start_time": start_time.isoformat(),
        "end_time": end_time.isoformat(),
        "duration_seconds": (end_time - start_time).total_seconds(),
        "success": error is None,
        "error": str(error) if error else None,
        "has_detailed_result": result is not None,
        "trace_id": trace_id if trace_id else "No trace ID available",
        "retry_count": retry_count,
        "total_attempts": retry_count + 1,
        "retry_info": "No retries needed" if retry_count == 0 else f"Succeeded after {retry_count} retry(s)",
    }

    info_file = execution_folder / "execution_info.json"
    import json

    with open(info_file, "w", encoding="utf-8") as f:
        json.dump(execution_info, f, ensure_ascii=False, indent=2)
    return info_file


def run_complete_workflow(
    db_path, user_input, result_folder=None, question_metadata=None
):
    """
    Run the complete SQL assistant workflow, including SQL generation, review,
    compliance check, execution, and result interpretation.

    Args:
        db_path: Path to the SQLite database
        user_input: Natural language query from user
        result_folder: Optional folder to save execution results
        question_metadata: Optional dict with 'difficulty' and 'category' fields

    Returns:
        dict: Complete result data including SQL queries, compliance report, and interpretation
    """
    log_messages = []
    trace_id = None
    start_time = datetime.datetime.now()
    
    # Orchestrator-level retry configuration (for exceptions)
    max_crew_retries = int(os.getenv("MAX_CREW_RETRIES", "2"))
    retry_count = 0
    workflow_result = None
    
    # Business logic retry configuration (for compliance failures)
    max_business_retries = 2  # Max 2 retries (3 total attempts)

    # Initialize variables for fallback
    raw_sql = ""
    reviewed_sql = ""
    compliance_report = ""
    query_result = ""
    business_interpretation = ""

    # Check if database exists
    if not os.path.exists(db_path):
        error_msg = f"Database file {db_path} does not exist. Please ensure the database is available."
        log_messages.append(f"ERROR: {error_msg}")
        raise FileNotFoundError(error_msg)

    log_messages.append(f"Using database: {db_path}")
    log_messages.append(f"User input: {user_input}")

    db_schema = get_db_schema(db_path)
    sql_crew = SQLAssistantOrchestrator()

    try:
        # Use MCP adapter context manager for proper connection management
        with sql_crew.mcp_adapter as tools:
            # Use Langfuse context manager to create named span with retry mechanism
            with langfuse.start_as_current_span(name="sql_assistant_workflow") as span:
                # Get trace ID for later retrieval
                trace_id = span.trace_id
                print(f"[Langfuse] Trace created with ID: {trace_id}")
                
                # Add metadata
                span.update(metadata={
                    "user_input": user_input[:100],
                    "max_crew_retries": max_crew_retries,
                })
                
                # Orchestrator-level retry loop (for exceptions)
                while retry_count <= max_crew_retries and workflow_result is None:
                    try:
                        # Orchestrator retry suffix
                        orchestrator_suffix = f" (retry {retry_count})" if retry_count > 0 else ""
                        
                        with langfuse.start_as_current_span(
                            name=f"crew_execution{orchestrator_suffix}"
                        ) as execution_span:
                            print(f"[Orchestrator] Execution attempt {retry_count + 1}/{max_crew_retries + 1}")
                            
                            execution_span.update(metadata={
                                "orchestrator_attempt": retry_count + 1,
                                "is_orchestrator_retry": retry_count > 0
                            })
                            
                            # Business logic retry variables (reset for each orchestrator attempt)
                            business_retry_count = 0
                            previous_attempts = []
                            compliance_passed = False

                            # Business logic retry loop (within the same execution)
                            while business_retry_count <= max_business_retries:
                                attempt_num = business_retry_count + 1
                                business_suffix = f" (business_retry {business_retry_count})" if business_retry_count > 0 else ""
                                
                                print(f"[Business Logic] Attempt {attempt_num}/{max_business_retries + 1}")
                                
                                # Step 1-2: Generate and Review SQL
                                with langfuse.start_as_current_span(
                                    name=f"generate_sql{business_suffix}"
                                ) as sql_span:
                                    try:
                                        log_messages.append(f"Step 1-2 (Attempt {attempt_num}): Generating and reviewing SQL query...")
                                        
                                        # Build input with context from previous failures
                                        sql_input = {"user_input": user_input}
                                        if previous_attempts:
                                            # Add context about previous failed attempts
                                            context_info = "\n\nPrevious failed attempts:\n"
                                            for i, prev in enumerate(previous_attempts, 1):
                                                context_info += f"\nAttempt {i}:\n"
                                                context_info += f"SQL: {prev['sql'][:200]}\n"
                                                context_info += f"Compliance Issue: {prev['compliance_report'][:300]}\n"
                                            sql_input["previous_attempts_context"] = context_info
                                            log_messages.append(f"Including context from {len(previous_attempts)} previous attempt(s)")
                                        else:
                                            # First attempt - no context yet
                                            sql_input["previous_attempts_context"] = ""
                                        
                                        # Use the sql_generation_crew which internally runs both generation and review
                                        generation_result = sql_crew.sql_generation_crew.crew().kickoff(
                                            inputs=sql_input
                                        )
                                        
                                        # Extract SQL from Pydantic output
                                        if hasattr(generation_result, 'pydantic') and generation_result.pydantic:
                                            reviewed_sql = clean_sql_query(generation_result.pydantic.reviewed_sqlquery)
                                        else:
                                            # Fallback: parse from raw output
                                            reviewed_sql = clean_sql_query(generation_result.raw if hasattr(generation_result, 'raw') else str(generation_result))
                                        
                                        log_messages.append(f"Generated & Reviewed SQL: {reviewed_sql}")
                                        sql_span.update(metadata={
                                            "sql_query": reviewed_sql[:200],
                                            "has_context": len(previous_attempts) > 0,
                                            "business_attempt": attempt_num,
                                            "completed": True
                                        })
                                    except Exception as span_error:
                                        sql_span.update(metadata={
                                            "error": str(span_error),
                                            "error_type": type(span_error).__name__,
                                            "completed": False
                                        })
                                        print(f"[Langfuse] SQL generation span error: {span_error}")
                                        raise

                                # Step 2: Compliance Check
                                with langfuse.start_as_current_span(
                                    name=f"check_compliance{business_suffix}"
                                ) as compliance_span:
                                    try:
                                        log_messages.append("Step 2: Compliance check...")
                                        compliance_task = Task(
                                            description=f"""
                                            Check this SQL query for compliance and security issues: {reviewed_sql}
                                            Report any potential PII exposure or dangerous operations.
                                            """,
                                            agent=sql_crew.compliance_checker_agent(),
                                            expected_output="A compliance report with clear verdict",
                                        )
                                        compliance_crew = Crew(
                                            agents=[sql_crew.compliance_checker_agent()],
                                            tasks=[compliance_task],
                                        )
                                        compliance_result = compliance_crew.kickoff()
                                        compliance_report = str(compliance_result).strip()
                                        log_messages.append(f"Compliance report: {compliance_report}")
                                        
                                        # Check if compliance passed (only accept explicit PASS verdict)
                                        compliance_passed = "verdict: pass" in compliance_report.lower()
                                        
                                        compliance_span.update(metadata={
                                            "approved": compliance_passed,
                                            "business_attempt": attempt_num,
                                            "completed": True
                                        })
                                    except Exception as span_error:
                                        compliance_span.update(metadata={
                                            "error": str(span_error),
                                            "error_type": type(span_error).__name__,
                                            "completed": False
                                        })
                                        print(f"[Langfuse] Compliance check span error: {span_error}")
                                        raise
                                
                                # Check if we should retry
                                if compliance_passed:
                                    print(f"[Business Logic] Compliance passed on attempt {attempt_num}")
                                    break  # Exit business retry loop
                                elif business_retry_count < max_business_retries:
                                    # Store failed attempt for context
                                    previous_attempts.append({
                                        "sql": reviewed_sql,
                                        "compliance_report": compliance_report,
                                        "attempt_number": attempt_num
                                    })
                                    log_messages.append(f"⚠️  Compliance check failed on attempt {attempt_num}. Will retry with context...")
                                    print(f"[Business Logic] Compliance failed. Retry {business_retry_count + 1}/{max_business_retries}")
                                    business_retry_count += 1
                                else:
                                    # Max business retries reached
                                    print(f"[Business Logic] Max attempts ({max_business_retries + 1}) reached")
                                    break

                            # Step 3: Execute SQL query (only if compliance passed)
                            log_messages.append("Step 3: Executing SQL query...")
                            if compliance_passed:
                                query_result = run_query(reviewed_sql, db_path)
                                log_messages.append(f"Query result:\n{query_result}")

                                # Step 4: Interpret query results
                                with langfuse.start_as_current_span(name="interpret_results") as interpret_span:
                                    try:
                                        log_messages.append("Step 4: Interpreting query results...")
                                        interpretation_task = Task(
                                            description=f"""
                                            Interpret these SQL query results for business users:
                                            
                                            Original Request: {user_input}
                                            SQL Query: {reviewed_sql}
                                            Query Results: {query_result}
                                            
                                            Provide a business-friendly interpretation with insights and recommendations.
                                            """,
                                            agent=sql_crew.result_interpreter_agent(),
                                            expected_output="A comprehensive business interpretation of the query results",
                                        )
                                        interpretation_crew = Crew(
                                            agents=[sql_crew.result_interpreter_agent()],
                                            tasks=[interpretation_task],
                                        )
                                        interpretation_result = interpretation_crew.kickoff()
                                        business_interpretation = str(interpretation_result).strip()
                                        log_messages.append(
                                            f"Business interpretation:\n{business_interpretation}"
                                        )
                                        
                                        interpret_span.update(metadata={
                                            "interpretation_length": len(business_interpretation),
                                            "completed": True
                                        })
                                    except Exception as span_error:
                                        interpret_span.update(metadata={
                                            "error": str(span_error),
                                            "error_type": type(span_error).__name__,
                                            "completed": False
                                        })
                                        print(f"[Langfuse] Result interpretation span error: {span_error}")
                                        raise
                            else:
                                # Compliance failed after all retries
                                log_messages.append(
                                    f"❌ SQL query failed compliance check after {business_retry_count + 1} attempts."
                                )
                                query_result = f"Query not executed due to compliance issues after {business_retry_count + 1} attempts"
                                business_interpretation = "Interpretation not available, query was not executed"
                            
                            # Update execution span metadata
                            execution_span.update(metadata={
                                "business_retry_count": business_retry_count,
                                "total_business_attempts": business_retry_count + 1,
                                "compliance_passed": compliance_passed,
                                "compliance_failures": len(previous_attempts)
                            })
                            
                            workflow_result = True
                            print(f"[Orchestrator] Execution attempt {retry_count + 1} completed")
                            
                    except Exception as crew_error:
                        retry_count += 1
                        error_msg = str(crew_error)
                        print(f"[Orchestrator] Execution attempt {retry_count} failed with exception: {error_msg}")
                        log_messages.append(f"Orchestrator attempt {retry_count} failed: {error_msg}")
                        
                        # Orchestrator-level retry
                        if retry_count <= max_crew_retries:
                            print(f"[Orchestrator] Retrying... (attempt {retry_count + 1}/{max_crew_retries + 1})")
                            # Reset all state for fresh attempt
                            raw_sql = ""
                            reviewed_sql = ""
                            compliance_report = ""
                            query_result = ""
                            business_interpretation = ""
                        else:
                            print(f"[Orchestrator] Max retries ({max_crew_retries}) reached. Giving up.")
                            raise crew_error
                
                # Update completion status
                span.update(metadata={
                    "completed": True,
                    "orchestrator_retry_count": retry_count,
                    "total_orchestrator_attempts": retry_count + 1,
                })

    except Exception as span_error:
        print(f"[Langfuse] Failed to create span: {span_error}")
        # Don't execute fallback to avoid creating new traces
        # The error will be handled by the outer exception handler
        raise

    finally:
        # Ensure MCP adapter connections are properly closed
        sql_crew.stop()

    # Ensure all trace data is sent to Langfuse server
    try:
        langfuse.flush()
        print("[Langfuse] Trace data flushed successfully")
    except Exception as flush_error:
        print(f"[Langfuse] Failed to flush trace: {flush_error}")
        # Continue anyway, don't block the workflow

    end_time = datetime.datetime.now()

    # Prepare result data
    result_data = {
        "user_input": user_input,
        "raw_sql": raw_sql,
        "reviewed_sql": reviewed_sql,
        "compliance_report": compliance_report,
        "query_result": query_result,
        "business_interpretation": business_interpretation,
        "database_path": db_path,
        "execution_time": end_time.isoformat(),
        "trace_id": trace_id if trace_id else "No trace ID available",
        "orchestrator_retry_count": retry_count,
        "total_orchestrator_attempts": retry_count + 1,
        "retry_info": "No orchestrator retries needed" if retry_count == 0 else f"Succeeded after {retry_count} orchestrator retry(s)",
    }

    # Add question metadata if provided
    if question_metadata:
        result_data["difficulty"] = question_metadata.get("difficulty", "Unknown")
        result_data["category"] = question_metadata.get("category", "Unknown")

    # Calculate and add score
    if add_score_to_result:
        try:
            result_data = add_score_to_result(result_data)
        except Exception as e:
            # If scoring fails, add error info but continue
            result_data["score"] = {
                "error": f"Scoring failed: {str(e)}",
                "total_score": 0,
                "grade": "N/A"
            }

    # Save execution info if result folder is provided
    if result_folder:
        save_execution_info(
            result_folder, start_time, end_time, result_data, trace_id=trace_id, retry_count=retry_count
        )

    return result_data


def create_sql_generator_crew():
    """
    Create a crew focused solely on SQL generation.
    Maintained for backward compatibility.
    """
    orchestrator = SQLAssistantOrchestrator()
    return orchestrator.query_generator_crew.crew()


def create_sql_reviewer_crew():
    """
    Create a crew focused solely on SQL review and optimization.
    Maintained for backward compatibility.
    """
    orchestrator = SQLAssistantOrchestrator()
    return orchestrator.query_reviewer_crew.crew()


def create_sql_compliance_crew():
    """
    Create a crew focused solely on compliance checking.
    Maintained for backward compatibility.
    """
    orchestrator = SQLAssistantOrchestrator()
    return orchestrator.compliance_checker_crew.crew()


def create_result_folder(base_name="test_result"):
    """Create a folder to store test results."""
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    folder_name = f"{base_name}_{timestamp}"
    # Use absolute path based on project root
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    folder_path = Path(project_root) / "test_results" / folder_name
    folder_path.mkdir(parents=True, exist_ok=True)
    return folder_path


def save_execution_log(folder_path, log_content):
    """Save execution log information."""
    log_file = folder_path / "result.md"
    with open(log_file, "w", encoding="utf-8") as f:
        f.write(log_content)
    return log_file


def save_execution_result(folder_path, result_data):
    """Save execution result data."""
    result_file = folder_path / "execution_log.json"
    with open(result_file, "w", encoding="utf-8") as f:
        json.dump(result_data, f, ensure_ascii=False, indent=2)
    return result_file


def _update_env_db_path(db_path: str):
    """
    Update .env file with database path for MCP server cross-process access.

    This allows MCP server running in a separate terminal to access the
    database path set by the main application.
    """
    try:
        # Find project root
        project_root = Path(__file__).parent.parent.parent
        env_file = project_root / ".env"

        # Convert to absolute path
        if not os.path.isabs(db_path):
            db_path = os.path.abspath(db_path)

        env_var = "SQL_ASSISTANT_DB_PATH"

        # Read existing .env content
        env_lines = []
        db_path_found = False

        if env_file.exists():
            with open(env_file, "r") as f:
                for line in f:
                    if line.startswith(f"{env_var}="):
                        env_lines.append(f"{env_var}={db_path}\n")
                        db_path_found = True
                    else:
                        env_lines.append(line)

        # Add if not found
        if not db_path_found:
            env_lines.append(f"{env_var}={db_path}\n")

        # Write back
        with open(env_file, "w") as f:
            f.writelines(env_lines)

    except Exception as e:
        # Silent fail - not critical if .env update fails
        print(f"⚠️  Warning: Could not update .env file: {e}")


def list_test_case_folders():
    """List all available test case folders."""
    test_cases_dir = TEST_CASES_DIR
    if not os.path.exists(test_cases_dir):
        return []

    folders = []
    for item in os.listdir(test_cases_dir):
        folder_path = os.path.join(test_cases_dir, item)
        if os.path.isdir(folder_path):
            db_path = os.path.join(folder_path, "database.sqlite")
            json_path = os.path.join(folder_path, "questions.json")
            if os.path.exists(db_path) and os.path.exists(json_path):
                folders.append(
                    {
                        "name": item,
                        "folder": folder_path,
                        "database": db_path,
                        "questions": json_path,
                    }
                )
    return folders


def get_test_case_by_name(case_name):
    """Get test case paths by folder name."""
    folder_path = os.path.join(TEST_CASES_DIR, case_name)
    if not os.path.isdir(folder_path):
        return None

    db_path = os.path.join(folder_path, "database.sqlite")
    json_path = os.path.join(folder_path, "questions.json")

    if os.path.exists(db_path) and os.path.exists(json_path):
        return {
            "name": case_name,
            "folder": folder_path,
            "database": db_path,
            "questions": json_path,
        }
    return None


def list_available_test_cases():
    """List all available test case folders."""
    return list_test_case_folders()


def load_questions_from_json(json_file_path, question_index):
    """Load a question with a specific index from a JSON file.

    Supports both formats:
    1. New format: {"test_case_name": "...", "questions": [{"id": 0, "question": "...", ...}]}
    2. Legacy format: ["question1", "question2", ...]
    """
    try:
        with open(json_file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        # New structured format
        if isinstance(data, dict) and "questions" in data:
            questions = data["questions"]
            if 0 <= question_index < len(questions):
                question_obj = questions[question_index]
                # Add metadata to the question object
                question_obj["test_case_name"] = data.get("test_case_name", "unknown")
                question_obj["description"] = data.get("description", "")
                return question_obj
            else:
                raise IndexError(
                    f"Question index {question_index} is out of range (0-{len(questions)-1})"
                )

        # Legacy format: simple list
        elif isinstance(data, list):
            if 0 <= question_index < len(data):
                # Convert to new format for consistency
                return {
                    "id": question_index,
                    "question": data[question_index],
                    "category": "Unknown",
                    "difficulty": "Unknown",
                }
            else:
                raise IndexError(
                    f"Question index {question_index} is out of range (0-{len(data)-1})"
                )

        # Legacy format: dict with string keys
        elif isinstance(data, dict):
            if str(question_index) in data:
                return {
                    "id": question_index,
                    "question": data[str(question_index)],
                    "category": "Unknown",
                    "difficulty": "Unknown",
                }
            else:
                raise KeyError(
                    f"Question index {question_index} does not exist in the question set"
                )
        else:
            raise ValueError(
                "Incorrect JSON file format, should be a list or dictionary with 'questions' key"
            )
    except FileNotFoundError:
        raise FileNotFoundError(f"Question set file {json_file_path} not found")
    except json.JSONDecodeError:
        raise ValueError(
            f"Question set file {json_file_path} is not a valid JSON format"
        )


def run(db_path, user_input, result_folder=None):
    """
    Main function to run the SQL Assistant Crew.
    This function demonstrates the complete workflow from natural language
    input to SQL generation, review, compliance checking, and result interpretation.
    """

    log_messages = []

    # Check if database exists
    if not os.path.exists(db_path):
        error_msg = f"Database file {db_path} does not exist. Please ensure the database is available."
        log_messages.append(f"ERROR: {error_msg}")
        if result_folder:
            save_execution_log(result_folder, "\n".join(log_messages))
        raise FileNotFoundError(error_msg)

    log_messages.append(f"Using database: {db_path}")
    log_messages.append(f"User input: {user_input}")

    # Get database schema for context
    db_schema = get_db_schema(db_path)

    # Create the SQL Assistant crew
    sql_crew = SQLAssistantCrew()
    crew = sql_crew.crew()

    # Prepare inputs for the crew
    inputs = {"user_input": user_input, "db_schema": db_schema}

    log_messages.append("Starting SQL Assistant Crew workflow...")
    log_messages.append(f"User input: {user_input}")
    log_messages.append("-" * 50)

    # Execute the crew workflow
    try:
        # Use MCP adapter context manager for proper connection management
        with sql_crew.mcp_adapter as tools:
            result = crew.kickoff(inputs=inputs)

            # Extract the final SQL query from the result and clean it
            final_sql = clean_sql_query(str(result).strip())
            log_messages.append(f"Generated final SQL query: {final_sql}")

            # Execute the SQL query to get actual results
            log_messages.append("Executing SQL query...")
            query_result = run_query(final_sql, db_path)
            log_messages.append(f"Query result:\n{query_result}")

            # Prepare result data
            result_data = {
                "workflow_result": str(result),
                "sql_query": final_sql,
                "query_result": query_result,
                "user_input": user_input,
                "database_path": db_path,
                "execution_time": datetime.datetime.now().isoformat(),
            }

            # Save results if folder is provided
            if result_folder:
                save_execution_log(result_folder, "\n".join(log_messages))
                save_execution_result(result_folder, result_data)
                log_messages.append(f"Results saved to: {result_folder}")

            return result_data
    except Exception as e:
        error_msg = f"Error during crew execution: {e}"
        log_messages.append(f"ERROR: {error_msg}")
        if result_folder:
            save_execution_log(result_folder, "\n".join(log_messages))
        print(error_msg)
        return None
    finally:
        # Ensure MCP adapter connections are properly closed
        sql_crew.stop()


# run_complete_workflow and save_execution_info are now imported from orchestrator module
# The complete workflow logic has been moved to src/SQL_assistant/orchestrator/orchestrator.py


def run_individual_crews(db_path, user_input, result_folder=None):
    """
    Demonstrate running individual crews for specific tasks.
    This shows how to use the system for step-by-step processing.
    """

    log_messages = []

    # Check if database exists
    if not os.path.exists(db_path):
        error_msg = f"Database file {db_path} does not exist. Please ensure the database is available."
        log_messages.append(f"ERROR: {error_msg}")
        if result_folder:
            save_execution_log(result_folder, "\n".join(log_messages))
        raise FileNotFoundError(error_msg)

    log_messages.append(f"Using database: {db_path}")
    log_messages.append(f"User input: {user_input}")

    db_schema = get_db_schema(db_path)

    # Create a single crew instance to share agents
    sql_crew = SQLAssistantCrew()

    try:
        # Use MCP adapter context manager for proper connection management
        with sql_crew.mcp_adapter as tools:
            # Step 1: Generate SQL
            log_messages.append("Step 1: Generating SQL...")
            gen_task = Task(
                description=f"""
                Generate a SQL query for this request: {user_input}
                Use this database schema: {db_schema}
                """,
                agent=sql_crew.query_generator_agent(),
                expected_output="A syntactically correct SQL query",
            )
            gen_crew = Crew(agents=[sql_crew.query_generator_agent()], tasks=[gen_task])
            gen_result = gen_crew.kickoff()

            raw_sql = clean_sql_query(str(gen_result).strip())
            log_messages.append(f"Generated SQL: {raw_sql}")

            # Step 2: Review SQL
            log_messages.append("Step 2: Reviewing SQL...")
            review_task = Task(
                description=f"""
                Review this SQL query for correctness and performance: {raw_sql}
                Database schema: {db_schema}
                If the query is correct, return it unchanged.
                """,
                agent=sql_crew.query_reviewer_agent(),
                expected_output="An optimized or verified SQL query",
            )
            review_crew = Crew(
                agents=[sql_crew.query_reviewer_agent()], tasks=[review_task]
            )
            review_result = review_crew.kickoff()

            reviewed_sql = clean_sql_query(str(review_result).strip())
            log_messages.append(f"Reviewed SQL: {reviewed_sql}")

            # Step 3: Check Compliance
            log_messages.append("Step 3: Compliance check...")
            compliance_task = Task(
                description=f"""
                Check this SQL query for compliance and security issues: {reviewed_sql}
                Report any potential PII exposure or dangerous operations.
                """,
                agent=sql_crew.compliance_checker_agent(),
                expected_output="A compliance report with clear verdict",
            )
            compliance_crew = Crew(
                agents=[sql_crew.compliance_checker_agent()], tasks=[compliance_task]
            )
            compliance_result = compliance_crew.kickoff()

            compliance_report = str(compliance_result).strip()
            log_messages.append(f"Compliance report: {compliance_report}")

            # Step 4: Execute the SQL query if compliance check passes
            log_messages.append("Step 4: Executing SQL query...")
            if (
                "approved" in compliance_report.lower()
                or "compliant" in compliance_report.lower()
            ):
                query_result = run_query(reviewed_sql, db_path)
                log_messages.append(f"Query result:\n{query_result}")
            else:
                log_messages.append(
                    "SQL query did not pass compliance check and was not executed."
                )
                query_result = "Query not executed due to compliance issues"

            # Prepare result data
            result_data = {
                "raw_sql": raw_sql,
                "reviewed_sql": reviewed_sql,
                "compliance_report": compliance_report,
                "query_result": query_result,
                "user_input": user_input,
                "database_path": db_path,
                "execution_time": datetime.datetime.now().isoformat(),
            }

            # Save results if folder is provided
            if result_folder:
                save_execution_log(result_folder, "\n".join(log_messages))
                save_execution_result(result_folder, result_data)
                log_messages.append(f"Results saved to: {result_folder}")

            return result_data
    finally:
        # Ensure MCP adapter connections are properly closed
        sql_crew.stop()


def main():
    """Main function to handle command-line arguments and run the SQL Assistant workflow."""
    parser = argparse.ArgumentParser(
        description="SQL Assistant Crew - Natural Language to SQL Tool"
    )
    parser.add_argument(
        "--test-case",
        "-t",
        type=str,
        required=False,
        help="Test case folder name (e.g., 'sample_retail', 'ecommerce', 'hr_management')",
    )
    parser.add_argument(
        "--question-index",
        "-i",
        type=int,
        default=0,
        help="Index of the question to use from the test case (default: 0)",
    )
    # Workflow is always 'complete' now - argument removed for simplicity
    parser.add_argument(
        "--list-cases",
        "-l",
        action="store_true",
        help="List all available test cases",
    )

    args = parser.parse_args()

    # If the user requests to list test cases
    if args.list_cases:
        cases = list_available_test_cases()
        if not cases:
            print("No test cases found in test_cases/ directory")
            print(
                "Expected structure: test_cases/<case_name>/database.sqlite + questions.json"
            )
            return

        print("Available test cases:")
        print("=" * 70)
        for case in cases:
            print(f"📦 {case['name']}")
            print(f"   Database: {case['database']}")
            print(f"   Questions: {case['questions']}")

            # Load and display metadata
            try:
                with open(case["questions"], "r", encoding="utf-8") as f:
                    data = json.load(f)

                    # New format with metadata
                    if isinstance(data, dict) and "questions" in data:
                        print(f"   Description: {data.get('description', 'N/A')}")
                        questions = data["questions"]
                        print(f"   Total questions: {len(questions)}")

                        # Show question categories
                        categories = {}
                        for q in questions:
                            cat = q.get("category", "Unknown")
                            categories[cat] = categories.get(cat, 0) + 1

                        if categories:
                            print(
                                f"   Categories: {', '.join(f'{k}({v})' for k, v in categories.items())}"
                            )

                    # Legacy format
                    elif isinstance(data, list):
                        print(f"   Total questions: {len(data)}")
            except Exception as e:
                print(f"   Error reading file: {e}")

            print("-" * 70)
        return

    # Get test case name
    test_case_name = args.test_case

    # If no test case specified, show available cases and exit
    if not test_case_name:
        cases = list_available_test_cases()
        if not cases:
            print("❌ Error: No test cases found in test_cases/ directory")
            print("\nExpected structure:")
            print("  test_cases/<case_name>/")
            print("    ├── database.sqlite")
            print("    └── questions.json")
            return

        print("❌ Error: --test-case argument is required\n")
        print("Available test cases:")
        for case in cases:
            print(f"  • {case['name']}")
        print(
            "\nUsage: uv run python main.py --test-case <case_name> [--question-index 0]"
        )
        print("   or: uv run python main.py --list-cases")
        return

    # Get test case paths
    test_case = get_test_case_by_name(test_case_name)
    if not test_case:
        print(f"❌ Error: Test case '{test_case_name}' not found")
        print("\nAvailable test cases:")
        cases = list_available_test_cases()
        for case in cases:
            print(f"  • {case['name']}")
        return

    db_path = test_case["database"]
    questions_file = test_case["questions"]

    # Set the database path for tools to use (in-process and cross-process)
    set_database_path(db_path)

    # Also update .env file for MCP server running in separate terminal
    _update_env_db_path(db_path)

    # Load question
    try:
        question_data = load_questions_from_json(questions_file, args.question_index)

        # Extract question text
        if isinstance(question_data, dict):
            user_input = question_data.get("question", str(question_data))

            # Display with enhanced formatting
            print("=" * 70)
            print(f"📋 Test Case: {test_case_name}")
            if "description" in question_data and question_data["description"]:
                print(f"📝 Description: {question_data['description']}")
            print("-" * 70)
            print(f"🔢 Question ID: #{question_data.get('id', args.question_index)}")
            print(f"💬 Question: {user_input}")
            if "category" in question_data:
                print(f"🏷️  Category: {question_data['category']}")
            if "difficulty" in question_data:
                difficulty = question_data["difficulty"]
                emoji_map = {"Easy": "🟢", "Medium": "🟡", "Hard": "🔴"}
                emoji = emoji_map.get(difficulty, "⚪")
                print(f"{emoji} Difficulty: {difficulty}")
            print("=" * 70)
        else:
            user_input = str(question_data)
            print(f"📋 Test case: {test_case_name}")
            print(f"💬 Question #{args.question_index}: {user_input}")
    except Exception as e:
        print(f"❌ Failed to load question: {e}")
        return

    try:
        # Always run complete workflow (without result folder first)
        print(f"\n🚀 Starting complete workflow...\n")

        # Prepare question metadata
        question_meta = {
            "difficulty": question_data.get("difficulty", "Unknown"),
            "category": question_data.get("category", "Unknown"),
        }

        result = run_complete_workflow(
            db_path, user_input, result_folder=None, question_metadata=question_meta
        )

        if result:
            print("\n" + "=" * 80)
            print("✅ EXECUTION COMPLETE")
            print("=" * 80)

            # Question Info
            print(f"\n📝 Question: {result.get('user_input', 'N/A')}")

            # SQL Generation & Review
            print(f"\n🔍 SQL GENERATION & REVIEW:")
            print(f"├─ Raw SQL:      {result.get('raw_sql', 'N/A')[:100]}...")
            print(f"└─ Reviewed SQL: {result.get('reviewed_sql', 'N/A')[:100]}...")

            # Compliance Check
            compliance = result.get("compliance_report", "N/A")
            compliance_status = (
                "✅ PASSED"
                if "approved" in compliance.lower() or "safe" in compliance.lower()
                else "❌ FAILED"
            )
            print(f"\n🛡️  COMPLIANCE CHECK: {compliance_status}")
            if len(compliance) < 200:
                print(f"   {compliance}")
            else:
                print(f"   {compliance[:200]}...")

            # Query Execution
            query_result = result.get("query_result", "N/A")
            if "Query not executed" in query_result:
                print(f"\n⚠️  QUERY EXECUTION: NOT EXECUTED (Compliance issues)")
            elif "Query failed" in query_result:
                print(f"\n❌ QUERY EXECUTION: FAILED")
                print(f"   Error: {query_result[:200]}...")
            else:
                print(f"\n✅ QUERY EXECUTION: SUCCESS")
                print(f"   Results preview:")
                # Show first few lines of results
                result_lines = query_result.split("\n")
                for line in result_lines[:5]:
                    print(f"   {line}")
                if len(result_lines) > 5:
                    print(f"   ... ({len(result_lines) - 5} more lines)")

            # Business Interpretation
            if (
                "business_interpretation" in result
                and result["business_interpretation"]
                != "Interpretation not available, query was not executed"
            ):
                print(f"\n💡 BUSINESS INSIGHTS:")
                interpretation = result["business_interpretation"]
                if len(interpretation) < 300:
                    print(f"   {interpretation}")
                else:
                    print(f"   {interpretation[:300]}...")

            # Save results after successful execution
            result_folder = create_result_folder("run")
            save_execution_log(
                result_folder,
                "\n".join(
                    [
                        f"User Input: {result.get('user_input', 'N/A')}",
                        f"Raw SQL: {result.get('raw_sql', 'N/A')}",
                        f"Reviewed SQL: {result.get('reviewed_sql', 'N/A')}",
                        f"Compliance Report: {result.get('compliance_report', 'N/A')}",
                        f"Query Result: {result.get('query_result', 'N/A')}",
                        f"Business Interpretation: {result.get('business_interpretation', 'N/A')}",
                    ]
                ),
            )
            save_execution_result(result_folder, result)

            # Handle Langfuse trace data retrieval and saving
            trace_id = result.get("trace_id")
            if trace_id and trace_id != "No trace ID available":
                max_retries = 5
                retry_delay = 2  # seconds
                trace_saved = False

                for attempt in range(max_retries):
                    try:
                        print(
                            f"[Langfuse] Attempting to retrieve trace: {trace_id} (attempt {attempt + 1}/{max_retries})"
                        )

                        # Use get_client() to get authenticated client
                        langfuse_client = get_client()
                        trace = langfuse_client.api.trace.get(trace_id)

                        if trace:
                            # Save trace data to JSON file
                            trace_file_path = result_folder / "langfuse_trace.json"
                            with open(trace_file_path, "w", encoding="utf-8") as f:
                                json.dump(
                                    trace.dict() if hasattr(trace, "dict") else trace,
                                    f,
                                    indent=2,
                                    ensure_ascii=False,
                                    default=str,
                                )
                            print(f"[Langfuse] Trace saved successfully: {trace_id}")
                            trace_saved = True
                            break

                    except Exception as e:
                        # Handle NotFoundError specifically
                        if (
                            "NotFoundError" in str(type(e))
                            or "not found" in str(e).lower()
                        ):
                            if attempt < max_retries - 1:
                                print(
                                    f"[Langfuse] Trace not yet available, waiting {retry_delay} seconds before retry..."
                                )
                                time.sleep(retry_delay)
                                continue

                        # For the last attempt or other errors, record the error
                        if attempt == max_retries - 1:
                            error_file_path = result_folder / "langfuse_trace_error.txt"
                            with open(error_file_path, "w", encoding="utf-8") as f:
                                f.write(f"Trace ID: {trace_id}\n")
                                f.write(f"Max retries attempted: {max_retries}\n")
                                f.write(f"Final error type: {type(e).__name__}\n")
                                f.write(f"Final error message: {str(e)}\n")
                                f.write(
                                    f"Timestamp: {datetime.datetime.now().isoformat()}\n"
                                )
                                f.write(
                                    f"Possible cause: Trace not yet propagated to Langfuse backend\n"
                                )
                            print(
                                f"[Langfuse] Failed to retrieve trace after {max_retries} attempts: {e}"
                            )
                            break
                        else:
                            print(
                                f"[Langfuse] Error retrieving trace (attempt {attempt + 1}): {e}"
                            )
                            if attempt < max_retries - 1:
                                time.sleep(retry_delay)

                if not trace_saved:
                    print(f"[Langfuse] Unable to save trace data for ID: {trace_id}")

            else:
                print(
                    "[Langfuse] No trace ID available - execution completed without tracing"
                )
                # Create no trace information file
                no_trace_file_path = result_folder / "no_trace_info.txt"
                with open(no_trace_file_path, "w", encoding="utf-8") as f:
                    f.write("No trace ID was generated during execution.\n")
                    f.write("Possible reasons:\n")
                    f.write("1. Langfuse span creation failed\n")
                    f.write("2. Environment variables not properly set\n")
                    f.write("3. Langfuse service unavailable\n")
                    f.write(f"Timestamp: {datetime.datetime.now().isoformat()}\n")

            # Summary
            print(f"\n📊 SUMMARY:")
            print(f"├─ Database: {result.get('database_path', 'N/A')}")
            print(f"├─ Execution time: {result.get('execution_time', 'N/A')}")
            print(f"└─ Results saved to: {result_folder}")

            print("=" * 80)
        else:
            print("\n❌ Workflow execution failed - no results returned")

    except Exception as e:
        print(f"\n❌ An error occurred during execution:")
        print(f"   {str(e)}")
        import traceback

        traceback.print_exc()


def demo_run():
    """Show usage information when no arguments provided."""
    print("=" * 70)
    print("SQL Assistant - Natural Language to SQL (Complete Workflow)")
    print("=" * 70)
    print("\n No arguments provided. Usage:")
    print("\n1. List available test cases:")
    print("   uv run src/orchestrator/orchestrator.py --list-cases")
    print("\n2. Run a specific test case:")
    print(
        "   uv run src/orchestrator/orchestrator.py --test-case <case_name> --question-index <N>"
    )
    print("\n Examples:")
    print(
        "   uv run src/orchestrator/orchestrator.py --test-case sample_retail --question-index 0"
    )
    print(
        "   uv run src/orchestrator/orchestrator.py --test-case ecommerce -i 5"
    )
    print("\n Complete workflow includes:")
    print("   Generate → Review → Compliance Check → Execute → Business Interpretation")
    print("\nFor more options:")
    print("   uv run src/orchestrator/orchestrator.py --help")
    print("\n" + "=" * 70)


if __name__ == "__main__":
    # Check for command-line arguments
    import sys

    if len(sys.argv) > 1:
        main()
    else:
        demo_run()
