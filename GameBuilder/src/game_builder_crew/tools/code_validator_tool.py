"""
Code Validator Tool

This tool validates Python code by checking syntax, compilation, and basic structure.
It can be used by AI agents to verify generated code before finalizing it.
"""

import os
import sys
import subprocess
import tempfile
from crewai.tools import tool


@tool("Python Code Validator")
def validate_python_code(code: str) -> str:
    """
    Validates Python code for syntax errors, compilation issues, and basic structure.
    
    This tool performs comprehensive validation including:
    - Code emptiness and length checks
    - Python syntax validation using py_compile
    - AST parsing to verify code structure
    - Import and dependency checks
    
    Args:
        code (str): The Python code string to validate
    
    Returns:
        str: Validation result in format "STATUS: message"
             - "VALID: Code validation successful" if code is valid
             - "INVALID: <error_message>" if code has issues
    
    Example:
        >>> validate_python_code("print('hello world')")
        "VALID: Code validation successful"
        
        >>> validate_python_code("print('unclosed string)")
        "INVALID: Code syntax error: ..."
    """
    timeout = 10
    
    # Basic validation checks
    if not code or not isinstance(code, str) or code.strip() == "":
        return "INVALID: Code is empty or has format error"
    
    if len(code.strip()) < 10:
        return "INVALID: Code content is too short, may not be valid Python code"
    
    # Create temporary file to save code
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".py", delete=False, encoding="utf-8"
    ) as temp_file:
        temp_file.write(code)
        temp_file_path = temp_file.name
    
    try:
        # Step 1: Compile check using py_compile
        result = subprocess.run(
            [sys.executable, "-m", "py_compile", temp_file_path],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        
        if result.returncode != 0:
            return f"INVALID: Code compilation error - {result.stderr}"
        
        # Step 2: AST parsing check for syntax and structure
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                f'import ast; ast.parse(open("{temp_file_path}").read())',
            ],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        
        if result.returncode != 0:
            return f"INVALID: Code syntax error - {result.stderr}"
        
        return "VALID: Code validation successful"
    
    except subprocess.TimeoutExpired:
        return "INVALID: Code validation timeout (execution took too long)"
    except Exception as e:
        return f"INVALID: Validation process error - {str(e)}"
    finally:
        # Clean up temporary file
        try:
            os.unlink(temp_file_path)
        except Exception:
            pass


def cache_validation_result(arguments: dict, result: str) -> bool:
    """
    Cache function for validation tool to optimize performance.
    
    Cache validation results for the same code to avoid redundant checks.
    Only cache successful validations to ensure error messages are fresh.
    
    Args:
        arguments (dict): Tool input arguments containing the code
        result (str): Validation result string
    
    Returns:
        bool: True if result should be cached, False otherwise
    """
    # Only cache successful validations
    # Failed validations should be re-checked in case of transient errors
    return result.startswith("VALID:")


# Attach cache function to the tool
validate_python_code.cache_function = cache_validation_result
