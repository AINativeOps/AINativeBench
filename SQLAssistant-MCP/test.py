#!/usr/bin/env python
"""
Batch testing script for SQL Assistant with Auto MCP Server Management

Features:
- Automatically starts MCP server
- Auto-detects available port
- Syncs port from .env file
- Gracefully shuts down MCP server
"""

import os
import sys
import json
import subprocess
from pathlib import Path
from datetime import datetime
import argparse
import time
import socket


class Colors:
    """Terminal colors for better output"""

    HEADER = "\033[95m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    END = "\033[0m"
    BOLD = "\033[1m"


def print_colored(text, color):
    """Print colored text"""
    print(f"{color}{text}{Colors.END}")


def wait_for_port(host: str, port: int, timeout: float = 30.0) -> None:
    """
    Wait for TCP port to be open or timeout.

    Args:
        host: Host to connect to
        port: Port to check
        timeout: Maximum time to wait in seconds

    Raises:
        TimeoutError: If port is not available within timeout
    """
    start = time.time()
    while True:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return  # Port is open
        except OSError:
            if time.time() - start > timeout:
                raise TimeoutError(f"Timeout waiting for {host}:{port}")
            time.sleep(0.2)


def find_test_cases(test_cases_dir):
    """Find all valid test cases in the test_cases directory"""
    test_cases = []

    if not os.path.exists(test_cases_dir):
        print_colored(
            f"❌ Test cases directory not found: {test_cases_dir}", Colors.RED
        )
        return []

    for item in os.listdir(test_cases_dir):
        case_path = os.path.join(test_cases_dir, item)

        # Skip if not a directory
        if not os.path.isdir(case_path):
            continue

        # Check for required files
        db_path = os.path.join(case_path, "database.sqlite")
        questions_path = os.path.join(case_path, "questions.json")

        if os.path.exists(db_path) and os.path.exists(questions_path):
            # Load questions to get count
            try:
                with open(questions_path, "r", encoding="utf-8") as f:
                    data = json.load(f)

                if isinstance(data, dict) and "questions" in data:
                    questions = data["questions"]
                    question_count = len(questions)
                    description = data.get("description", "")
                elif isinstance(data, list):
                    question_count = len(data)
                    description = ""
                else:
                    continue

                test_cases.append(
                    {
                        "name": item,
                        "path": case_path,
                        "database": db_path,
                        "questions_file": questions_path,
                        "question_count": question_count,
                        "description": description,
                    }
                )
            except Exception as e:
                print_colored(
                    f"⚠️  Warning: Failed to load {questions_path}: {e}", Colors.YELLOW
                )

    # Sort test cases by name (numeric order)
    test_cases.sort(key=lambda x: int(x["name"]) if x["name"].isdigit() else x["name"])

    return test_cases


log_dir = None  # Global variable for log directory


def setup_logging():
    """Setup logging directory structure."""
    global log_dir
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_dir = Path(__file__).parent / "logs" / f"test_run_{timestamp}"
    log_dir.mkdir(parents=True, exist_ok=True)
    print_colored(f"\n📝 Logging enabled", Colors.CYAN)
    print_colored(
        f"   Log directory: {log_dir.relative_to(Path(__file__).parent)}", Colors.CYAN
    )
    return log_dir


def run_test(test_case_name, question_index, project_root):
    """Run a single test with PID tracking for explicit process control"""
    cmd = [
        "uv",
        "run",
        "python",
        "src/orchestrator/orchestrator.py",
        "--test-case",
        test_case_name,
        "--question-index",
        str(question_index),
    ]

    print_colored(f"\n{'='*80}", Colors.CYAN)
    print_colored(f"Running: {' '.join(cmd[2:])}", Colors.CYAN)
    print_colored(f"{'='*80}\n", Colors.CYAN)

    # Set up environment with correct PYTHONPATH
    env = os.environ.copy()
    src_path = project_root / "src"
    if "PYTHONPATH" in env:
        env["PYTHONPATH"] = f"{src_path}{os.pathsep}{env['PYTHONPATH']}"
    else:
        env["PYTHONPATH"] = str(src_path)

    # Use Popen to track orchestrator PID for explicit process control
    log_handle = None
    try:
        if log_dir:
            log_file = log_dir / f"{test_case_name}_q{question_index}.log"
            log_handle = open(log_file, "w", encoding="utf-8")
            proc = subprocess.Popen(
                cmd,
                stdout=log_handle,
                stderr=subprocess.STDOUT,
                text=True,
                cwd=project_root,
                env=env,
            )
        else:
            proc = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                text=True,
                cwd=project_root,
                env=env,
            )

        # Wait for process with timeout
        try:
            returncode = proc.wait(timeout=7200)  # 4 hour timeout

            if log_handle:
                log_handle.close()
                log_handle = None

            return {
                "success": returncode == 0,
                "return_code": returncode,
                "output": "",
            }

        except subprocess.TimeoutExpired:
            # Manually kill orchestrator process by PID
            print_colored(
                f"\n⏱️  Test exceeded 4 hour timeout (PID: {proc.pid})", Colors.YELLOW
            )

            try:
                # Try graceful termination first
                proc.terminate()
                proc.wait(timeout=5)
                print_colored("  ✅ Orchestrator process gracefully terminated", Colors.GREEN)
            except subprocess.TimeoutExpired:
                # Force kill if needed
                proc.kill()
                proc.wait(timeout=2)
                print_colored("  ⚠️  Orchestrator process forcefully terminated", Colors.YELLOW)

            if log_handle:
                log_handle.close()
                log_handle = None

            # Record skipped test
            skipped_file = project_root / "test_results" / "skipped_tests.txt"
            skipped_file.parent.mkdir(parents=True, exist_ok=True)
            with open(skipped_file, "a", encoding="utf-8") as f:
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                f.write(
                    f"[{timestamp}] {test_case_name} - Question {question_index} - Timeout (>4 hours)\n"
                )

            return {"success": False, "return_code": -2, "output": ""}

    except Exception as e:
        print_colored(f"\n❌ Error running test: {e}", Colors.RED)
        if log_handle:
            try:
                log_handle.close()
            except:
                pass
        return {"success": False, "return_code": -1, "output": str(e)}


def main():
    parser = argparse.ArgumentParser(
        description="Batch testing script for SQL Assistant with Auto MCP Management"
    )
    parser.add_argument(
        "--test-case", "-t", type=str, help="Run only a specific test case (optional)"
    )
    parser.add_argument(
        "--max-questions",
        "-m",
        type=int,
        help="Maximum number of questions to test per case (optional)",
    )
    parser.add_argument(
        "--question-index",
        "-i",
        type=int,
        help="Run only a specific question index (requires --test-case)",
    )
    parser.add_argument(
        "--continue-on-error",
        "-c",
        action="store_true",
        help="Continue testing even if a test fails",
    )
    parser.add_argument(
        "--no-mcp-server",
        action="store_true",
        help="Skip MCP server management (assume server is already running)",
    )
    parser.add_argument(
        "--log",
        "-l",
        action="store_true",
        help="Enable logging of test outputs to logs/ directory",
    )

    args = parser.parse_args()

    # Setup paths
    project_root = Path(__file__).parent
    test_cases_dir = project_root / "test_cases"

    # Setup logging if requested
    if args.log:
        setup_logging()

    # MCP Server Management
    server_proc = None
    if not args.no_mcp_server:
        # Parse host from MCP_SERVER_URL or use default
        mcp_url = os.environ.get("MCP_SERVER_URL", "http://127.0.0.1:8150/sse")
        try:
            # Extract host from URL (e.g., http://127.0.0.1:8150/sse -> 127.0.0.1)
            if "://" in mcp_url:
                host_part = mcp_url.split("://")[1].split("/")[0]
                host = host_part.split(":")[0]
            else:
                host = "127.0.0.1"
        except Exception:
            host = "127.0.0.1"

        # Build MCP server command (let server auto-detect port)
        # Use uv run to ensure correct Python environment with all dependencies
        server_cmd = [
            "uv",
            "run",
            "python",
            "src/tools/mcp_server.py",
            "--host",
            host,
        ]

        # If environment specifies port, use it
        if "MCP_PORT" in os.environ:
            port = int(os.environ["MCP_PORT"])
            server_cmd.extend(["--port", str(port)])
            print_colored(f"📌 Using port from environment: {port}", Colors.BLUE)

        # Start MCP server (inherit stdout/stderr for real-time output)
        print_colored(
            f"\n🚀 Starting MCP server: {' '.join(server_cmd)}", Colors.HEADER
        )
        print_colored("=" * 80, Colors.CYAN)
        try:
            server_proc = subprocess.Popen(
                server_cmd,
                cwd=str(project_root),
                # stdout/stderr not redirected - will print in real-time
            )
        except Exception as e:
            print_colored(f"\n❌ Failed to start MCP server: {e}", Colors.RED)
            return 1

        try:
            # Wait for server to start and update .env
            print_colored(f"⏳ Waiting for MCP server to start...", Colors.YELLOW)
            time.sleep(24)  # Give server time to start and write .env

            # Detect actual port from .env file
            actual_port = 8150  # Default port
            env_file = project_root / ".env"

            if env_file.exists():
                try:
                    with open(env_file, "r", encoding="utf-8") as f:
                        for line in f:
                            if line.strip().startswith("MCP_SERVER_URL="):
                                updated_url = line.strip().split("=", 1)[1].strip('"')
                                if (
                                    "://" in updated_url
                                    and ":" in updated_url.split("://")[1]
                                ):
                                    try:
                                        url_parts = updated_url.split("://")[1].split(
                                            "/"
                                        )
                                        host_port = url_parts[0]
                                        if ":" in host_port:
                                            actual_port = int(host_port.split(":")[1])
                                            print_colored(
                                                f"📝 Detected MCP server port from .env: {actual_port}",
                                                Colors.GREEN,
                                            )
                                    except (ValueError, IndexError):
                                        print_colored(
                                            f"⚠️  Could not parse port from URL: {updated_url}",
                                            Colors.YELLOW,
                                        )
                                break
                except Exception as e:
                    print_colored(f"⚠️  Could not read .env file: {e}", Colors.YELLOW)
            else:
                print_colored(
                    f"⚠️  .env file not found, using default port: {actual_port}",
                    Colors.YELLOW,
                )

            # Wait for port to be ready
            print_colored("=" * 80, Colors.CYAN)
            print_colored(
                f"⏳ Waiting for MCP server to be ready at {host}:{actual_port}...",
                Colors.YELLOW,
            )
            wait_for_port(host, actual_port, timeout=30)
            print_colored(
                f"✅ MCP server is ready at http://{host}:{actual_port}", Colors.GREEN
            )

            # Update environment variable for consistency
            os.environ["MCP_SERVER_URL"] = f"http://{host}:{actual_port}/sse"
            print_colored(
                f"🔗 Using MCP server URL: {os.environ['MCP_SERVER_URL']}", Colors.CYAN
            )
            print_colored("=" * 80 + "\n", Colors.CYAN)

        except TimeoutError as e:
            print_colored(f"❌ {e}", Colors.RED)
            if server_proc and server_proc.poll() is None:
                server_proc.terminate()
            return 1
        except Exception as e:
            print_colored(f"❌ Error during MCP server startup: {e}", Colors.RED)
            if server_proc and server_proc.poll() is None:
                server_proc.terminate()
            return 1

    try:
        # Run tests (original logic)
        return _run_tests(args, project_root, test_cases_dir)
    finally:
        # Gracefully shutdown MCP server
        if server_proc and server_proc.poll() is None:
            print_colored("\n" + "=" * 80, Colors.CYAN)
            print_colored("🛑 Stopping MCP server...", Colors.YELLOW)
            server_proc.terminate()
            try:
                server_proc.wait(timeout=10)
                print_colored("✅ MCP server stopped successfully", Colors.GREEN)
            except subprocess.TimeoutExpired:
                print_colored(
                    "⚠️  MCP server did not stop gracefully, forcing termination...",
                    Colors.YELLOW,
                )
                server_proc.kill()
                print_colored("🔴 MCP server forcefully terminated", Colors.RED)
            print_colored("=" * 80, Colors.CYAN)
        print_colored("🎉 Done.\n", Colors.HEADER)


def _run_tests(args, project_root, test_cases_dir):
    """Run the actual tests (extracted from original main())"""

    print_colored("=" * 80, Colors.HEADER)
    print_colored("SQL Assistant - Batch Testing", Colors.HEADER)
    print_colored("=" * 80 + "\n", Colors.HEADER)

    # Find all test cases
    all_test_cases = find_test_cases(test_cases_dir)

    if not all_test_cases:
        print_colored("❌ No test cases found!", Colors.RED)
        return 1

    # Filter test cases if specified
    if args.test_case:
        all_test_cases = [tc for tc in all_test_cases if tc["name"] == args.test_case]
        if not all_test_cases:
            print_colored(f"❌ Test case '{args.test_case}' not found!", Colors.RED)
            return 1

    # Display test cases
    print_colored(f"Found {len(all_test_cases)} test case(s):", Colors.BLUE)
    for tc in all_test_cases:
        print(f"  • {tc['name']}: {tc['question_count']} questions")
        if tc["description"]:
            print(f"    └─ {tc['description']}")
    print()

    # Track results
    total_tests = 0
    passed_tests = 0
    failed_tests = 0
    skipped_tests = 0
    results = []

    start_time = datetime.now()

    # Run tests
    for test_case in all_test_cases:
        case_name = test_case["name"]
        question_count = test_case["question_count"]

        print_colored(f"\n{'#'*80}", Colors.HEADER)
        print_colored(f"# Test Case: {case_name}", Colors.HEADER)
        print_colored(f"# Questions: {question_count}", Colors.HEADER)
        print_colored(f"{'#'*80}\n", Colors.HEADER)

        # Determine which questions to run
        if args.question_index is not None:
            question_indices = [args.question_index]
        else:
            max_q = args.max_questions if args.max_questions else question_count
            question_indices = range(min(max_q, question_count))

        for q_index in question_indices:
            total_tests += 1

            print_colored(
                f"\n[{total_tests}] Testing Question {q_index}...", Colors.BLUE
            )

            result = run_test(case_name, q_index, project_root)

            # Record result
            test_result = {
                "test_case": case_name,
                "question_index": q_index,
                "success": result["success"],
                "return_code": result["return_code"],
            }
            results.append(test_result)

            # Update counters
            if result["success"]:
                passed_tests += 1
                print_colored(f"\n✅ Question {q_index} PASSED", Colors.GREEN)
            else:
                failed_tests += 1
                is_timeout = (
                    result["return_code"] == -2
                )  # Timeout has special return code

                if is_timeout:
                    print_colored(
                        f"\n⏱️  Question {q_index} TIMEOUT - continuing to next test",
                        Colors.YELLOW,
                    )
                else:
                    print_colored(
                        f"\n❌ Question {q_index} FAILED (exit code: {result['return_code']})",
                        Colors.RED,
                    )

                    if not args.continue_on_error:
                        print_colored(
                            "\n⚠️  Stopping due to failure (use --continue-on-error to continue)",
                            Colors.YELLOW,
                        )
                        break

            # Test interval - 30 seconds to ensure trace is fully written and system resources are released
            time.sleep(30)

        # Break outer loop if not continuing on error (but not for timeouts)
        # Check if there are non-timeout failures
        has_non_timeout_failure = any(
            not r["success"] and r["return_code"] != -2 for r in results
        )
        if has_non_timeout_failure and not args.continue_on_error:
            break

    end_time = datetime.now()
    duration = (end_time - start_time).total_seconds()

    # Print summary
    print_colored("\n\n" + "=" * 80, Colors.HEADER)
    print_colored("TEST SUMMARY", Colors.HEADER)
    print_colored("=" * 80, Colors.HEADER)

    print(f"\nTotal tests run:    {total_tests}")
    print_colored(f"✅ Passed:          {passed_tests}", Colors.GREEN)
    print_colored(f"❌ Failed:          {failed_tests}", Colors.RED)

    if total_tests > 0:
        success_rate = (passed_tests / total_tests) * 100
        if success_rate >= 80:
            color = Colors.GREEN
        elif success_rate >= 50:
            color = Colors.YELLOW
        else:
            color = Colors.RED

        print_colored(f"Success rate:       {success_rate:.1f}%", color)

    print(f"\nDuration:           {duration:.1f} seconds")
    print(
        f"Average per test:   {duration/total_tests:.1f} seconds"
        if total_tests > 0
        else ""
    )

    # Detailed results
    if failed_tests > 0:
        print_colored("\n\nFailed Tests:", Colors.RED)
        for result in results:
            if not result["success"]:
                print(
                    f"  • {result['test_case']} - Question {result['question_index']} (exit code: {result['return_code']})"
                )

    print_colored("\n" + "=" * 80, Colors.HEADER)

    # Return exit code
    return 0 if failed_tests == 0 else 1


if __name__ == "__main__":
    try:
        exit_code = main()
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print_colored("\n\n⚠️  Testing interrupted by user", Colors.YELLOW)
        sys.exit(130)
    except Exception as e:
        print_colored(f"\n\n❌ Unexpected error: {e}", Colors.RED)
        import traceback

        traceback.print_exc()
        sys.exit(1)
