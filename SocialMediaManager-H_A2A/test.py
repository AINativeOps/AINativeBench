#!/usr/bin/env python
"""
Automated test script for Shakespeare X Post A2A System

This script automatically:
1. Starts all required A2A services (MCP, Topic Analyzer, Content Generator, Post Reviewer)
2. Runs all test cases in the test_cases/ directory
3. Cleans up all services on exit

Usage:
    python test.py              # Run all tests without logging
    python test.py --log        # Run all tests with logging enabled
    python test.py -l           # Short form of --log
"""

import argparse
import subprocess
import sys
import time
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
import os

ROOT_DIR = Path(__file__).parent
TEST_CASES_DIR = ROOT_DIR / "test_cases"

# Global variables
processes = {}
log_dir = None
log_files = {}  # Track log file handles

# Default ports (will be updated from .env)
MCP_PORT = 8150
TOPIC_ANALYZER_PORT = 10001
CONTENT_GENERATOR_PORT = 10002
POST_REVIEWER_PORT = 10003

# Services configuration for Shakespeare X Post
SERVICES = {
    "mcp": {
        "cmd": ["uv", "run", "mcp_server", "--no-update-env"],
        "name": "MCP Server",
        "port": MCP_PORT,
    },
    "topic_analyzer": {
        "cmd": ["uv", "run", "topic_analyzer_server", "--no-update-env"],
        "name": "Topic Analyzer",
        "port": TOPIC_ANALYZER_PORT,
    },
    "content_generator": {
        "cmd": ["uv", "run", "content_generator_server", "--no-update-env"],
        "name": "Content Generator",
        "port": CONTENT_GENERATOR_PORT,
    },
    "post_reviewer": {
        "cmd": ["uv", "run", "post_reviewer_server", "--no-update-env"],
        "name": "Post Reviewer",
        "port": POST_REVIEWER_PORT,
    },
}


# Color codes for terminal output
class Colors:
    HEADER = "\033[95m"
    OKBLUE = "\033[94m"
    OKCYAN = "\033[96m"
    OKGREEN = "\033[92m"
    WARNING = "\033[93m"
    FAIL = "\033[91m"
    ENDC = "\033[0m"
    BOLD = "\033[1m"


def print_sep(title=""):
    """Print a separator line."""
    width = 70
    if title:
        padding = (width - len(title) - 2) // 2
        print(
            f"\n{Colors.HEADER}{Colors.BOLD}{'='*padding} {title} {'='*padding}{Colors.ENDC}"
        )
    else:
        print(Colors.HEADER + "=" * width + Colors.ENDC)


def print_success(msg):
    print(f"{Colors.OKGREEN}✅ {msg}{Colors.ENDC}")


def print_info(msg):
    print(f"{Colors.OKCYAN}ℹ️  {msg}{Colors.ENDC}")


def print_warning(msg):
    print(f"{Colors.WARNING}⚠️  {msg}{Colors.ENDC}")


def print_error(msg):
    print(f"{Colors.FAIL}❌ {msg}{Colors.ENDC}")


def get_port_from_url(url: str, default: int) -> int:
    """Extract port from URL."""
    if url and ":" in url:
        try:
            port_part = url.split(":")[-1].split("/")[0]
            return int(port_part)
        except (ValueError, IndexError):
            pass
    return default


def reload_config():
    """Reload .env configuration and update global port variables."""
    global MCP_PORT, TOPIC_ANALYZER_PORT, CONTENT_GENERATOR_PORT, POST_REVIEWER_PORT

    load_dotenv(override=True)

    MCP_PORT = get_port_from_url(os.getenv("MCP_SERVER_URL"), 8150)
    TOPIC_ANALYZER_PORT = get_port_from_url(os.getenv("TOPIC_ANALYZER_URL"), 10001)
    CONTENT_GENERATOR_PORT = get_port_from_url(
        os.getenv("CONTENT_GENERATOR_URL"), 10002
    )
    POST_REVIEWER_PORT = get_port_from_url(os.getenv("POST_REVIEWER_URL"), 10003)

    SERVICES["mcp"]["port"] = MCP_PORT
    SERVICES["topic_analyzer"]["port"] = TOPIC_ANALYZER_PORT
    SERVICES["content_generator"]["port"] = CONTENT_GENERATOR_PORT
    SERVICES["post_reviewer"]["port"] = POST_REVIEWER_PORT


def setup_logging():
    """Setup logging directory structure."""
    global log_dir

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_dir = ROOT_DIR / "logs" / f"test_run_{timestamp}"
    log_dir.mkdir(parents=True, exist_ok=True)

    print_info(f"Logging enabled: {log_dir.relative_to(ROOT_DIR)}")
    return log_dir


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


def force_kill_process(pid):
    """Forcefully terminate a process."""
    try:
        subprocess.run(["kill", "-15", pid], capture_output=True, timeout=2)
        time.sleep(0.5)

        check = subprocess.run(["ps", "-p", pid], capture_output=True, timeout=2)
        if check.returncode == 0:
            subprocess.run(["kill", "-9", pid], capture_output=True, timeout=2)
            time.sleep(0.3)
        return True
    except Exception:
        return False


def force_clean_ports_aggressive():
    """Force clean all service ports to ensure port availability"""
    ports = [MCP_PORT, TOPIC_ANALYZER_PORT, CONTENT_GENERATOR_PORT, POST_REVIEWER_PORT]
    port_names = ["MCP Server", "Topic Analyzer", "Content Generator", "Post Reviewer"]

    killed_count = 0
    for port, name in zip(ports, port_names):
        pids = check_port_usage(port)
        if pids:
            print_info(f"🔨 Force cleaning {name} (port {port}): {len(pids)} process(es)")
            for pid in pids:
                try:
                    subprocess.run(["kill", "-9", pid], capture_output=True, timeout=1)
                    killed_count += 1
                except:
                    pass

    if killed_count > 0:
        print_success(f"Force terminated {killed_count} process(es)")
        time.sleep(2)  # Wait for system cleanup
    else:
        print_success("All ports are clear")

    return killed_count


def cleanup_existing_processes():
    """Clean up leftover processes."""
    print_sep("Pre-launch Cleanup")

    ports = [MCP_PORT, TOPIC_ANALYZER_PORT, CONTENT_GENERATOR_PORT, POST_REVIEWER_PORT]

    found_any = False

    for port in ports:
        pids = check_port_usage(port)
        if pids:
            found_any = True
            print_warning(f"Port {port} is in use by PIDs: {', '.join(pids)}")
            for pid in pids:
                if force_kill_process(pid):
                    print_success(f"Terminated PID {pid}")

    if found_any:
        print_info("Waiting for processes to terminate...")
        time.sleep(2)
    else:
        print_success("Environment is clean")

    print("")


def start_service(key):
    """Start a service."""
    cfg = SERVICES[key]
    print_info(f"Starting {cfg['name']} (:{cfg['port']})...")

    try:
        if log_dir:
            log_file = log_dir / f"{key}_server.log"
            log_handle = open(log_file, "w", encoding="utf-8")
            log_files[key] = log_handle
            stdout = log_handle
            stderr = log_handle
        else:
            stdout = subprocess.DEVNULL
            stderr = subprocess.DEVNULL

        # Build command with port parameter
        cmd = cfg["cmd"] + ["--port", str(cfg["port"])]
        
        proc = subprocess.Popen(
            cmd,
            cwd=ROOT_DIR,
            stdout=stdout,
            stderr=stderr,
        )
        processes[key] = proc

        wait_seconds = 24 if key == "mcp" else 30
        time.sleep(wait_seconds)

        if proc.poll() is None:
            print_success(f"{cfg['name']} started (PID: {proc.pid})")
            return True
        else:
            print_error(f"{cfg['name']} failed to start")
            return False
    except Exception as e:
        print_error(f"Error starting {cfg['name']}: {e}")
        return False


def stop_service(key):
    """Stop a service."""
    if key not in processes:
        return

    proc = processes[key]
    cfg = SERVICES[key]
    print_info(f"Stopping {cfg['name']}...")

    try:
        proc.terminate()
        try:
            proc.wait(timeout=3)
            print_success(f"{cfg['name']} stopped")
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=1)
            print_success(f"{cfg['name']} force stopped")
    except Exception:
        print_warning(f"Issue stopping {cfg['name']}")
    finally:
        if key in log_files:
            try:
                log_files[key].close()
            except:
                pass
            del log_files[key]


def start_all():
    """Start all services."""
    print_sep("Start Services")

    reload_config()
    cleanup_existing_processes()

    print_info("Starting all services...\n")

    for key in ["mcp", "topic_analyzer", "content_generator", "post_reviewer"]:
        if not start_service(key):
            print_error("Failed to start services, cleaning up...")
            stop_all()
            sys.exit(1)

    print_sep()
    print_success("All services started successfully")
    print("")


def stop_all():
    """Stop all services."""
    print_sep("Stop Services")
    for key in reversed(
        ["mcp", "topic_analyzer", "content_generator", "post_reviewer"]
    ):
        stop_service(key)
    print_success("All services stopped")
    print("")


def get_test_cases():
    """Retrieve all test cases."""
    cases = []
    if not TEST_CASES_DIR.exists():
        return cases

    for item in TEST_CASES_DIR.iterdir():
        if item.is_file() and item.suffix == ".json" and not item.name.startswith("."):
            cases.append(item.name)
    return sorted(cases)


def run_test_case(case_file, timeout_counts):
    """Run a single test case with timeout handling.

    Args:
        case_file: Name of the test case file
        timeout_counts: Dictionary tracking timeout counts per test case

    Returns:
        tuple: (success: bool, should_retry: bool)
    """
    case_name = Path(case_file).stem
    print_sep(f"Test: {case_name}")

    cmd = ["uv", "run", "shakespeare_orchestrator", f"test_cases/{case_file}"]

    log_handle = None
    try:
        if log_dir:
            log_file = log_dir / f"orchestrator_{case_name}.log"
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
                print_success(f"{case_name} test completed")
                return True, False
            else:
                print_error(f"{case_name} test failed (exit code: {returncode})")
                return False, False

        except subprocess.TimeoutExpired:
            # Manually kill orchestrator process
            print_warning(
                f"\n⏱️  {case_name} timed out after 4 hours, terminating process (PID: {proc.pid})..."
            )

            try:
                proc.terminate()
                proc.wait(timeout=5)
                print_success("Process gracefully terminated")
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=2)
                print_warning("Process forcefully terminated")

            if log_handle:
                log_handle.close()
                log_handle = None

            raise  # Re-raise to trigger test case timeout handling

    except subprocess.TimeoutExpired:
        # Record timeout for this test case
        timeout_counts[case_name] = timeout_counts.get(case_name, 0) + 1
        current_count = timeout_counts[case_name]

        print_warning(f"\n⏱️  {case_name} test case timed out after 4 hours (timeout #{current_count})")

        # Log timeout
        timeout_file = ROOT_DIR / "test_results" / "timeout_log.txt"
        timeout_file.parent.mkdir(parents=True, exist_ok=True)
        with open(timeout_file, "a", encoding="utf-8") as f:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            f.write(f"[{timestamp}] {case_name} - Timeout #{current_count} (>4 hours)\n")

        # Stop all services
        print_info("\n🛑 Stopping servers...")
        stop_all()

        # Clean ports for 3 minutes
        print_info("⏰ 3-minute break, forcing port cleanup to ensure resource release...")
        for i in range(1, 4):
            print_info(f"\n🔨 [{i}/3] Port cleanup round {i}...")
            force_clean_ports_aggressive()
            time.sleep(60)

        # Restart services
        print_info("\n🚀 Restarting servers...")
        start_all()

        if current_count == 1:
            print_info(f"\n🔄 Will retry {case_name} test case...\n")
            return False, True
        else:
            print_warning(f"\n⚠️  {case_name} second timeout, skipping this test case\n")
            return False, False

    except Exception as e:
        print_error(f"{case_name} execution error: {e}")
        if log_handle:
            try:
                log_handle.close()
            except:
                pass
        return False, False


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Run Shakespeare X Post A2A automated tests",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python test.py          # Run all tests without logging
  python test.py --log    # Run all tests with logging enabled
  python test.py -l       # Short form of --log
        """,
    )
    parser.add_argument(
        "--log",
        "-l",
        action="store_true",
        help="Enable logging of all server and orchestrator outputs to logs/ directory",
    )

    args = parser.parse_args()

    print_sep("Shakespeare X Post A2A - Automated Tests")

    if args.log:
        setup_logging()

    # Get test cases
    cases = get_test_cases()
    if not cases:
        print_error("No test cases found in test_cases/")
        sys.exit(1)

    print(f"\n📋 Found {len(cases)} test case(s):")
    for i, case in enumerate(cases, 1):
        print(f"  {i}. {Path(case).stem}")
    print("")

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
                print_sep()
                print_info(f"🔄 Completed {test_count} tests, performing preventive service restart...")
                print_sep()
                stop_all()

                print_info("\n⏰ 3-minute break, forcing port cleanup to ensure resource release...")
                for j in range(1, 4):
                    print_info(
                        f"\n🔨 [{j}/3] Port cleanup round {j}..."
                    )
                    force_clean_ports_aggressive()
                    time.sleep(60)

                print_info("\n🚀 Starting service restart...")
                start_all()
                print_success("\n✅ Service restart complete, continuing tests...\n")
            else:
                time.sleep(30)  # Test interval - 30 seconds to ensure trace is fully written and system resources are released

        # Output summary
        print_sep("Test Summary")
        passed = sum(1 for v in results.values() if v)
        total = len(results)

        print(f"\n📊 Results:")
        print(f"  Total: {total} test(s)")
        print(f"  Passed: {passed} ✅")
        print(f"  Failed: {total - passed} ❌")

        print("\n📋 Detailed results:")
        for case, success in results.items():
            status = "✅ Passed" if success else "❌ Failed"
            print(f"  {Path(case).stem}: {status}")

        if log_dir:
            print(f"\n📝 All logs saved to: {log_dir.relative_to(ROOT_DIR)}")
            print(f"  - MCP Server: mcp_server.log")
            print(f"  - Topic Analyzer: topic_analyzer_server.log")
            print(f"  - Content Generator: content_generator_server.log")
            print(f"  - Post Reviewer: post_reviewer_server.log")
            print(f"  - Orchestrator runs: orchestrator_<test_case>.log")

        exit_code = 0 if passed == total else 1

    except KeyboardInterrupt:
        print_warning("\n\nTests interrupted by user")
        exit_code = 130
    except Exception as e:
        print_error(f"\n\nTest run error: {e}")
        exit_code = 1
    finally:
        stop_all()

    print_sep("Complete")
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
