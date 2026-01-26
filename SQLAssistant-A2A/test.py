#!/usr/bin/env python3

import argparse
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
import json

ROOT_DIR = Path(__file__).parent
TEST_CASES_DIR = ROOT_DIR / "test_cases"

processes = {}
log_dir = None  # Will be set if logging is enabled

# Global variables for ports (will be set by reload_config)
MCP_PORT = 8123
SQL_GENERATION_PORT = 10001
COMPLIANCE_CHECKER_PORT = 10002
RESULT_INTERPRETER_PORT = 10003

# Services configuration for SQL Assistant
SERVICES = {
    "mcp": {
        "cmd": [
            "uv",
            "run",
            "python",
            "src/tools/mcp_server.py",
            "--host",
            "127.0.0.1",
        ],
        "name": "MCP Server",
    },
    "sql_generation": {
        "cmd": ["uv", "run", "a2a_sql_generation"],
        "name": "SQL Generation",
    },
    "compliance_checker": {
        "cmd": ["uv", "run", "a2a_compliance_checker"],
        "name": "Compliance Checker",
    },
    "result_interpreter": {
        "cmd": ["uv", "run", "a2a_result_interpreter"],
        "name": "Result Interpreter",
    },
}


def get_port_from_url(url: str, default: int) -> int:
    """Extract port from URL."""
    if url and ":" in url:
        try:
            # Split by : and get the last part, then split by / to remove path
            port_part = url.split(":")[-1].split("/")[0]
            return int(port_part)
        except (ValueError, IndexError):
            pass
    return default


def reload_config():
    """Reload .env configuration and update global port variables."""
    global MCP_PORT, SQL_GENERATION_PORT, COMPLIANCE_CHECKER_PORT, RESULT_INTERPRETER_PORT

    # Reload .env file (override existing env vars)
    load_dotenv(override=True)

    # Read actual ports from .env (or use defaults)
    MCP_PORT = get_port_from_url(os.getenv("MCP_SERVER_URL"), 8123)
    SQL_GENERATION_PORT = get_port_from_url(os.getenv("SQL_GENERATION_A2A_URL"), 10001)
    COMPLIANCE_CHECKER_PORT = get_port_from_url(
        os.getenv("COMPLIANCE_CHECKER_A2A_URL"), 10002
    )
    RESULT_INTERPRETER_PORT = get_port_from_url(
        os.getenv("RESULT_INTERPRETER_A2A_URL"), 10003
    )

    # Update SERVICES with current ports
    SERVICES["mcp"]["port"] = MCP_PORT
    SERVICES["sql_generation"]["port"] = SQL_GENERATION_PORT
    SERVICES["compliance_checker"]["port"] = COMPLIANCE_CHECKER_PORT
    SERVICES["result_interpreter"]["port"] = RESULT_INTERPRETER_PORT


def setup_logging():
    """Setup logging directory structure."""
    global log_dir

    # Create logs directory with timestamp
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_dir = ROOT_DIR / "logs" / f"test_run_{timestamp}"
    log_dir.mkdir(parents=True, exist_ok=True)

    print(f"\n📝 Logging enabled")
    print(f"   Log directory: {log_dir.relative_to(ROOT_DIR)}")
    return log_dir


def print_sep(title=""):
    """Print a separator line."""
    width = 70
    if title:
        padding = (width - len(title) - 2) // 2
        print(f"\n{'='*padding} {title} {'='*padding}")
    else:
        print("=" * width)


def get_process_details(pattern):
    """Get detailed information about matching processes."""
    try:
        result = subprocess.run(
            ["ps", "aux"], capture_output=True, text=True, timeout=5
        )

        details = []
        for line in result.stdout.splitlines():
            if pattern in line and "ps aux" not in line:
                parts = line.split()
                if len(parts) >= 11:
                    pid = parts[1]
                    cpu = parts[2]
                    mem = parts[3]
                    cmd = " ".join(parts[10:])
                    details.append({"pid": pid, "cpu": cpu, "mem": mem, "cmd": cmd})
        return details
    except Exception:
        return []


def check_port_usage(port):
    """Check whether the port is in use."""
    try:
        result = subprocess.run(
            ["lsof", "-i", f":{port}", "-t"], capture_output=True, text=True, timeout=5
        )
        pids = result.stdout.strip().split("\n") if result.stdout.strip() else []
        return [pid for pid in pids if pid]
    except Exception:
        return []


def force_kill_process(pid, name):
    """Forcefully terminate a process."""
    try:
        # Try SIGTERM first
        subprocess.run(["kill", "-15", pid], capture_output=True, timeout=2)
        time.sleep(0.5)

        # Check if process is still running
        check = subprocess.run(["ps", "-p", pid], capture_output=True, timeout=2)

        if check.returncode == 0:
            # Still running, use SIGKILL
            subprocess.run(["kill", "-9", pid], capture_output=True, timeout=2)
            time.sleep(0.3)

        return True
    except Exception as e:
        print(f"    ⚠️  Failed to terminate PID {pid}: {e}")
        return False


def force_clean_ports_aggressive():
    """Force clean all service ports to ensure port availability"""
    ports = [
        MCP_PORT,
        SQL_GENERATION_PORT,
        COMPLIANCE_CHECKER_PORT,
        RESULT_INTERPRETER_PORT,
    ]
    port_names = [
        "MCP Server",
        "SQL Generation",
        "Compliance Checker",
        "Result Interpreter",
    ]

    killed_count = 0
    for port, name in zip(ports, port_names):
        pids = check_port_usage(port)
        if pids:
            print(f"  🔨 Force cleaning {name} (port {port}): {len(pids)} process(es)")
            for pid in pids:
                try:
                    subprocess.run(["kill", "-9", pid], capture_output=True, timeout=1)
                    killed_count += 1
                except:
                    pass

    if killed_count > 0:
        print(f"  ✅ Force terminated {killed_count} process(es)")
        time.sleep(2)  # Wait for system cleanup
    else:
        print("  ✅ All ports are clear")

    return killed_count


def cleanup_existing_processes():
    """Thoroughly clean up leftover processes that may interfere."""
    print("\n" + "=" * 70)
    print("🧹 Pre-launch environment cleanup")
    print("=" * 70)

    # Define process keywords and descriptions to clean up
    process_patterns = [
        ("mcp_server", "MCP Server", MCP_PORT),
        ("a2a_sql_generation", "SQL Generation", SQL_GENERATION_PORT),
        ("a2a_compliance_checker", "Compliance Checker", COMPLIANCE_CHECKER_PORT),
        ("a2a_result_interpreter", "Result Interpreter", RESULT_INTERPRETER_PORT),
    ]

    # Step 1: check port usage
    print("\n🔌 Checking port usage...")
    port_issues = []
    for pattern, name, port in process_patterns:
        pids = check_port_usage(port)
        if pids:
            port_issues.append((name, port, pids))
            print(f"  🔴 Port {port} ({name}) is in use: PIDs {', '.join(pids)}")

    if not port_issues:
        print("  ✅ All ports are free")
        print("\n" + "=" * 70)
        print("✅ Environment is clean, ready to start services")
        print("=" * 70 + "\n")
        return

    # Step 2: perform cleanup
    print("\n🗑️  Starting process cleanup...")
    cleaned_count = 0
    failed_pids = []

    # Clean up processes occupying the ports
    for name, port, pids in port_issues:
        for pid in pids:
            print(f"\n  Cleaning process PID {pid} occupying port {port} ({name})...")
            if force_kill_process(pid, f"Port {port}"):
                print(f"    ✅ Terminated PID {pid}")
                cleaned_count += 1
            else:
                failed_pids.append(pid)

    # Step 3: wait for processes to terminate
    if cleaned_count > 0:
        print(f"\n⏳ Waiting for processes to terminate...")
        time.sleep(10)

    # Step 4: verify cleanup results
    print("\n🔍 Verifying cleanup results...")
    remaining_ports = []

    for pattern, name, port in process_patterns:
        pids = check_port_usage(port)
        if pids:
            remaining_ports.append((name, port, pids))

    # Output final results
    print("\n" + "=" * 70)
    if not remaining_ports:
        print("✅ Cleanup complete! All remaining processes terminated")
        print(f"   Cleaned {cleaned_count} process(es)")
    else:
        print("⚠️  Cleanup finished but issues remain:")

        if remaining_ports:
            print("\n  Ports still in use:")
            for name, port, pids in remaining_ports:
                print(f"    ❌ Port {port} ({name}): PIDs {', '.join(pids)}")

        if failed_pids:
            print(
                f"\n  Processes that could not be terminated: {', '.join(failed_pids)}"
            )

        print("\n  Manual cleanup is recommended:")
        for name, port, pids in remaining_ports:
            for pid in pids:
                print(f"    sudo kill -9 {pid}")

        print("\n❌ Environment not fully cleaned; startup may fail")
        response = input("\nContinue starting services? (y/N): ").strip().lower()
        if response != "y":
            print("\nStartup cancelled")
            sys.exit(1)

    print("=" * 70 + "\n")


def verify_service_running(key):
    """Verify whether a service is running."""
    cfg = SERVICES[key]
    port = cfg.get("port")

    # Check if process exists
    if key in processes:
        proc = processes[key]
        if proc.poll() is not None:
            return False, "Process has exited"

    # Check if port is being listened
    if port:
        pids = check_port_usage(port)
        if not pids:
            return False, f"Port {port} is not being listened"

    return True, "Running normally"


def start_service(key):
    """Start a service."""
    cfg = SERVICES[key]
    print(f"  🚀 Starting {cfg['name']} (:{cfg['port']})...", end=" ", flush=True)

    try:
        # Setup output redirection based on logging setting
        if log_dir:
            # Create log file for this service
            log_file = log_dir / f"{key}_server.log"
            stdout_file = open(log_file, "w", encoding="utf-8")
            stderr_file = stdout_file  # Combine stdout and stderr
        else:
            stdout_file = subprocess.DEVNULL
            stderr_file = subprocess.DEVNULL

        # Build command with port parameter
        cmd = cfg["cmd"] + ["--port", str(cfg["port"])]
        
        proc = subprocess.Popen(
            cmd,
            cwd=ROOT_DIR,
            stdout=stdout_file,
            stderr=stderr_file,
        )
        processes[key] = proc

        # Store file handle for later cleanup
        if log_dir:
            processes[f"{key}_logfile"] = stdout_file

        wait_seconds = 24 if key == "mcp" else 30
        time.sleep(wait_seconds)

        if proc.poll() is None:
            print("✅")
            return True
        else:
            print("❌ (process exited)")
            return False
    except Exception as e:
        print(f"❌ ({e})")
        return False


def stop_service(key):
    """Stop a service."""
    if key not in processes:
        return

    proc = processes[key]
    print(f"🛑 Stopping {SERVICES[key]['name']}...", end=" ", flush=True)

    try:
        proc.terminate()
        try:
            proc.wait(timeout=3)
            print("✅")
        except subprocess.TimeoutExpired:
            proc.kill()
            try:
                proc.wait(timeout=1)
            except:
                pass  # Ignore errors during force kill
            print("✅")
        except KeyboardInterrupt:
            # If interrupted during wait, force kill immediately
            proc.kill()
            try:
                proc.wait(timeout=1)
            except:
                pass
            print("✅")
    except Exception:
        print("⚠️")
    finally:
        # Close log file if exists
        logfile_key = f"{key}_logfile"
        if logfile_key in processes:
            try:
                processes[logfile_key].close()
            except:
                pass
            del processes[logfile_key]


def verify_env_config():
    """Validate .env configuration."""
    print("📋 Validating .env configuration...")

    # Reload configuration to get latest values
    reload_config()

    # Check if .env exists
    env_file = ROOT_DIR / ".env"
    if not env_file.exists():
        print("⚠️  .env file not found; default ports will be used")
        return True

    # Display current configuration
    print(
        f"  MCP_SERVER_URL: {os.getenv('MCP_SERVER_URL', 'Not set')} (Port: {MCP_PORT})"
    )
    print(
        f"  SQL_GENERATION_A2A_URL: {os.getenv('SQL_GENERATION_A2A_URL', 'Not set')} (Port: {SQL_GENERATION_PORT})"
    )
    print(
        f"  COMPLIANCE_CHECKER_A2A_URL: {os.getenv('COMPLIANCE_CHECKER_A2A_URL', 'Not set')} (Port: {COMPLIANCE_CHECKER_PORT})"
    )
    print(
        f"  RESULT_INTERPRETER_A2A_URL: {os.getenv('RESULT_INTERPRETER_A2A_URL', 'Not set')} (Port: {RESULT_INTERPRETER_PORT})"
    )

    # Warn if ports are not standard
    if MCP_PORT != 8123:
        print(f"⚠️  MCP Server using non-standard port: {MCP_PORT} (default: 8123)")
    if SQL_GENERATION_PORT != 10001:
        print(
            f"⚠️  SQL Generation using non-standard port: {SQL_GENERATION_PORT} (default: 10001)"
        )
    if COMPLIANCE_CHECKER_PORT != 10002:
        print(
            f"⚠️  Compliance Checker using non-standard port: {COMPLIANCE_CHECKER_PORT} (default: 10002)"
        )
    if RESULT_INTERPRETER_PORT != 10003:
        print(
            f"⚠️  Result Interpreter using non-standard port: {RESULT_INTERPRETER_PORT} (default: 10003)"
        )

    print("✅ Configuration validation complete\n")
    return True


def start_all():
    """Start all services."""
    print_sep("Start Services")

    # Verify configuration first
    if not verify_env_config():
        sys.exit(1)

    # Clean up existing processes before starting
    cleanup_existing_processes()

    # Start services
    print("🚀 Starting all services...\n")
    failed_services = []

    for key in ["mcp", "sql_generation", "compliance_checker", "result_interpreter"]:
        if not start_service(key):
            failed_services.append(SERVICES[key]["name"])

    if failed_services:
        print(
            f"\n❌ Failed to start the following services: {', '.join(failed_services)}"
        )
        print("Cleaning up services that were started...")
        stop_all()
        sys.exit(1)

    # Verify all services are running
    print("\n🔍 Verifying service status...\n")
    all_ok = True

    for key in ["mcp", "sql_generation", "compliance_checker", "result_interpreter"]:
        running, message = verify_service_running(key)
        status = "✅" if running else "❌"
        print(f"  {status} {SERVICES[key]['name']}: {message}")
        if not running:
            all_ok = False

    if not all_ok:
        print("\n❌ Some services failed validation, cleaning up...")
        stop_all()
        sys.exit(1)

    print("\n" + "=" * 70)
    print("✅ All services started and verified successfully")
    print("=" * 70 + "\n")


def stop_all():
    """Stop all services."""
    print_sep("Stop Services")
    for key in reversed(
        ["mcp", "sql_generation", "compliance_checker", "result_interpreter"]
    ):
        stop_service(key)
    print("\n✅ All services have been stopped")


def get_test_cases():
    """Retrieve all test cases."""
    cases = []
    if not TEST_CASES_DIR.exists():
        return cases

    for item in TEST_CASES_DIR.iterdir():
        if item.is_dir():
            # Check if it has database and questions
            db_file = item / "database.sqlite"
            questions_file = item / "questions.json"
            if db_file.exists() and questions_file.exists():
                cases.append(item.name)

    return sorted(cases)


def run_test_case(case_name, timeout_counts):
    """Run a single test case with timeout handling.

    Args:
        case_name: Name of the test case
        timeout_counts: Dictionary tracking timeout counts per test case

    Returns:
        tuple: (success: bool, should_retry: bool)
    """
    print_sep(f"Test Case: {case_name}")

    # Read questions
    questions_file = TEST_CASES_DIR / case_name / "questions.json"
    try:
        with open(questions_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict) and "questions" in data:
                questions = data["questions"]
            elif isinstance(data, list):
                questions = data
            else:
                print(f"❌ Invalid questions format in {case_name}")
                return False, False
    except Exception as e:
        print(f"❌ Error loading questions: {e}")
        return False, False

    print(f"\n📝 Running {len(questions)} question(s) in {case_name}...\n")

    passed_count = 0
    for idx in range(len(questions)):
        print(f"  Question {idx}...", end=" ", flush=True)

        cmd = [
            "uv",
            "run",
            "python",
            "src/orchestrator/orchestrator.py",
            "--test-case",
            case_name,
            "--question-index",
            str(idx),
        ]

        log_handle = None
        try:
            if log_dir:
                log_file = log_dir / f"{case_name}_q{idx}.log"
                log_handle = open(log_file, "w", encoding="utf-8")
                proc = subprocess.Popen(
                    cmd,
                    cwd=ROOT_DIR,
                    stdout=log_handle,
                    stderr=subprocess.STDOUT,
                    text=True,
                )
            else:
                proc = subprocess.Popen(
                    cmd,
                    cwd=ROOT_DIR,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    text=True,
                )

            try:
                returncode = proc.wait(timeout=7200)  # 4 hour timeout

                if log_handle:
                    log_handle.close()
                    log_handle = None

                if returncode == 0:
                    print("✅")
                    passed_count += 1
                else:
                    print(f"❌ (exit code: {returncode})")

            except subprocess.TimeoutExpired:
                # Manually kill orchestrator process
                print(
                    f"\n⏱️  Question {idx} timed out after 4 hours, terminating process (PID: {proc.pid})..."
                )

                try:
                    proc.terminate()
                    proc.wait(timeout=5)
                    print(f"  ✅ Process gracefully terminated")
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=2)
                    print(f"  ⚠️  Process forcefully terminated")

                if log_handle:
                    log_handle.close()
                    log_handle = None

                raise  # Re-raise to trigger test case timeout handling

        except subprocess.TimeoutExpired:
            # Record timeout for this test case
            timeout_counts[case_name] = timeout_counts.get(case_name, 0) + 1
            current_count = timeout_counts[case_name]

            print(f"\n⏱️  {case_name} test case timed out after 4 hours (timeout #{current_count})")

            # Log timeout
            timeout_file = ROOT_DIR / "test_results" / "timeout_log.txt"
            timeout_file.parent.mkdir(parents=True, exist_ok=True)
            with open(timeout_file, "a", encoding="utf-8") as f:
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                f.write(
                    f"[{timestamp}] {case_name} - Timeout #{current_count} (>4 hours)\n"
                )

            # Stop all services
            print("\n🛑 Stopping servers...")
            stop_all()

            # Clean ports for 3 minutes
            print("⏰ 3-minute break, forcing port cleanup to ensure resource release...")
            for i in range(1, 4):
                print(f"\n🔨 [{i}/3] Port cleanup round {i}...")
                force_clean_ports_aggressive()
                time.sleep(60)

            # Restart services
            print("\n🚀 Restarting servers...")
            start_all()

            if current_count == 1:
                print(f"\n🔄 Will retry {case_name} test case...\n")
                return False, True
            else:
                print(f"\n⚠️  {case_name} second timeout, skipping this test case\n")
                return False, False

        except Exception as e:
            print(f"❌ ({e})")
            if log_handle:
                try:
                    log_handle.close()
                except:
                    pass
            # Continue to next question

    success = passed_count == len(questions)
    if success:
        print(
            f"\n✅ {case_name}: All questions passed ({passed_count}/{len(questions)})"
        )
    else:
        print(f"\n❌ {case_name}: {passed_count}/{len(questions)} passed")

    return success, False


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Run SQL Assistant A2A automated tests",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python test.py                    # Run all tests without logging
  python test.py --log              # Run all tests with logging enabled
  python test.py -l                 # Short form of --log
        """,
    )
    parser.add_argument(
        "--log",
        "-l",
        action="store_true",
        help="Enable logging of all server and orchestrator outputs to logs/ directory",
    )

    args = parser.parse_args()

    print_sep("SQL Assistant A2A Tests")

    # Setup logging if requested
    if args.log:
        setup_logging()

    # Retrieve test cases
    cases = get_test_cases()
    if not cases:
        print("❌ No test cases found")
        sys.exit(1)

    print(f"\n📋 Found {len(cases)} test case(s):")
    for i, case in enumerate(cases, 1):
        print(f"  {i}. {case}")

    try:
        # Start all services
        start_all()

        # Run all tests
        print_sep("Run Tests")
        results = {}
        timeout_counts = {}  # Track timeout counts per test case
        test_count = 0

        i = 0
        while i < len(cases):
            case = cases[i]
            success, should_retry = run_test_case(case, timeout_counts)

            if should_retry:
                # Retry the same test case, don't increment i
                continue
            else:
                # Move to next test case
                results[case] = success
                i += 1
                test_count += 1

            # Restart server every 30 tests
            if test_count % 30 == 0 and test_count < len(cases):
                print(f"\n{'='*70}")
                print(f"🔄 Completed {test_count} tests, performing preventive service restart...")
                print(f"{'='*70}")
                stop_all()

                print("\n⏰ 3-minute break, forcing port cleanup to ensure resource release...")
                for j in range(1, 4):
                    print(f"\n🔨 [{j}/3] Port cleanup round {j}...")
                    force_clean_ports_aggressive()
                    time.sleep(60)

                print("\n🚀 Starting service restart...")
                start_all()
                print("\n✅ Service restart complete, continuing tests...\n")
            else:
                time.sleep(30)  # Test interval - 30 seconds to ensure trace is fully written and system resources are released

        # Output summary
        print_sep("Test Summary")
        passed = sum(1 for v in results.values() if v)
        total = len(results)

        print(f"\nTotal: {total} test(s)")
        print(f"Passed: {passed} ✅")
        print(f"Failed: {total - passed} ❌")

        print("\nDetailed results:")
        for case, passed_flag in results.items():
            status = "✅ Passed" if passed_flag else "❌ Failed"
            print(f"  {case}: {status}")

        # Print log location if logging was enabled
        if log_dir:
            print(f"\n📝 All logs saved to: {log_dir.relative_to(ROOT_DIR)}")
            print(f"   - MCP Server: mcp_server.log")
            print(f"   - SQL Generation: sql_generation_server.log")
            print(f"   - Compliance Checker: compliance_checker_server.log")
            print(f"   - Result Interpreter: result_interpreter_server.log")
            print(f"   - Test runs: <case_name>_q<idx>.log")

        # Exit code
        exit_code = 0 if passed == total else 1

    except KeyboardInterrupt:
        print("\n\n⚠️  Tests interrupted by user")
        exit_code = 130
    except Exception as e:
        print(f"\n\n❌ Test run error: {e}")
        exit_code = 1
    finally:
        # Stop all services
        stop_all()

    print_sep("Complete")
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
