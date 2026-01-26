#!/usr/bin/env python3

import argparse
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).parent
TEST_CASES_DIR = ROOT_DIR / "test_cases"

processes = {}
log_dir = None  # Will be set if logging is enabled
timeout_attempts = {}  # Track timeout attempts per test case
TIMEOUT_LOG_FILE = None  # Will be set in main
FAST_MODE = False  # Fast mode flag

# Global variables for ports (will be set by reload_config)
MCP_PORT = 8150
OUTLINE_PORT = 10001
CHAPTER_PORT = 10002
REVIEWER_PORT = 10003

# Services configuration for Book Writing
SERVICES = {
    "mcp": {
        "cmd": ["uv", "run", "mcp_server", "--no-update-env"],
        "name": "MCP Server",
    },
    "outline": {
        "cmd": ["uv", "run", "outline_generator", "--no-update-env"],
        "name": "Outline Crew",
    },
    "chapter": {
        "cmd": ["uv", "run", "chapter_writer", "--no-update-env"],
        "name": "Chapter Writer",
    },
    "reviewer": {
        "cmd": ["uv", "run", "book_reviewer", "--no-update-env"],
        "name": "Book Reviewer",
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
    global MCP_PORT, OUTLINE_PORT, CHAPTER_PORT, REVIEWER_PORT

    # Reload .env file (override existing env vars)
    load_dotenv(override=True)

    # Read actual ports from .env (or use defaults)
    MCP_PORT = get_port_from_url(os.getenv("MCP_SERVER_URL"), 8150)
    OUTLINE_PORT = get_port_from_url(os.getenv("OUTLINE_GENERATOR_URL"), 10001)
    CHAPTER_PORT = get_port_from_url(os.getenv("CHAPTER_WRITER_URL"), 10002)
    REVIEWER_PORT = get_port_from_url(os.getenv("BOOK_REVIEWER_URL"), 10003)

    # Update SERVICES with current ports
    SERVICES["mcp"]["port"] = MCP_PORT
    SERVICES["outline"]["port"] = OUTLINE_PORT
    SERVICES["chapter"]["port"] = CHAPTER_PORT
    SERVICES["reviewer"]["port"] = REVIEWER_PORT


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
        # Use ps to get detailed information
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
        time.sleep(0.1 if FAST_MODE else 0.5)

        # Check if process is still running
        check = subprocess.run(["ps", "-p", pid], capture_output=True, timeout=2)

        if check.returncode == 0:
            # Still running, use SIGKILL
            subprocess.run(["kill", "-9", pid], capture_output=True, timeout=2)
            time.sleep(0.1 if FAST_MODE else 0.3)

        return True
    except Exception as e:
        print(f"    ⚠️  Failed to terminate PID {pid}: {e}")
        return False


def kill_orchestrator_process(proc, case_name):
    """Kill orchestrator process by PID"""
    if proc and proc.poll() is None:
        try:
            pid = proc.pid
            print(f"  🔨 Killing orchestrator process (PID: {pid})...")
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=2)
            print(f"  ✅ Orchestrator process terminated")
            return True
        except Exception as e:
            print(f"  ⚠️  Failed to kill orchestrator: {e}")
            return False
    return False


def force_clean_ports_aggressive():
    """Force clean all service ports to ensure port availability"""
    ports = [MCP_PORT, OUTLINE_PORT, CHAPTER_PORT, REVIEWER_PORT]
    port_names = ["MCP Server", "Outline Crew", "Chapter Writer", "Book Reviewer"]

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
        time.sleep(0.5 if FAST_MODE else 2)  # Wait for system cleanup
    else:
        print("  ✅ All ports are clear")

    return killed_count


def handle_timeout_cleanup(orchestrator_proc, case_name, attempt):
    """Handle timeout cleanup: kill orchestrator and servers, 3-minute cleanup period"""
    print(f"\n{'='*70}")
    print(f"⏱️  {case_name} test timed out (attempt #{attempt}, >4 hours)")
    print(f"{'='*70}")

    # 1. Kill orchestrator process (by PID)
    print("\n🔨 Step 1: Kill orchestrator process...")
    kill_orchestrator_process(orchestrator_proc, case_name)

    # 2. Kill all servers (by port)
    print("\n🔨 Step 2: Kill all servers...")
    stop_all()

    # 3. Three-minute cleanup period, multiple port checks and cleanups
    print("\n⏰ Step 3: 3-minute break, forcing port cleanup...")
    for i in range(3):
        print(f"\n🔨 [{i+1}/3] Port cleanup round {i+1}...")
        force_clean_ports_aggressive()
        if i < 2:
            time.sleep(5 if FAST_MODE else 60)

    print(f"\n✅ Timeout cleanup complete")
    print(f"{'='*70}\n")


def cleanup_existing_processes():
    """Thoroughly clean up leftover processes that may interfere."""
    print("\n" + "=" * 70)
    print("🧹 Pre-launch environment cleanup")
    print("=" * 70)

    # Define process keywords and descriptions to clean up
    process_patterns = [
        ("mcp_server", "MCP Server", MCP_PORT),
        ("outline_generator", "Outline Crew", OUTLINE_PORT),
        ("chapter_writer", "Chapter Writer", CHAPTER_PORT),
        ("book_reviewer", "Book Reviewer", REVIEWER_PORT),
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
        time.sleep(2 if FAST_MODE else 10)

    # Step 4: verify cleanup results
    print("\n🔍 Verifying cleanup results...")
    remaining_ports = []

    for pattern, name, port in process_patterns:
        # Check port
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
    if key not in SERVICES:
        return False, f"Service '{key}' not found in configuration"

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
    if key not in SERVICES:
        print(f"❌ Service '{key}' not found in configuration")
        return False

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

        wait_seconds = (
            (3 if key == "mcp" else 5) if FAST_MODE else (24 if key == "mcp" else 30)
        )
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

    # Display current configuration (now showing latest values)
    print("\n📋 Validating .env configuration...")
    print(f"  MCP_SERVER_URL: {os.getenv('MCP_SERVER_URL')} (Port: {MCP_PORT})")
    print(
        f"  OUTLINE_GENERATOR_URL: {os.getenv('OUTLINE_GENERATOR_URL')} (Port: {OUTLINE_PORT})"
    )
    print(
        f"  CHAPTER_WRITER_URL: {os.getenv('CHAPTER_WRITER_URL')} (Port: {CHAPTER_PORT})"
    )
    print(
        f"  BOOK_REVIEWER_URL: {os.getenv('BOOK_REVIEWER_URL')} (Port: {REVIEWER_PORT})"
    )
    print("✅ Configuration validation complete\n")
    return True


def start_all():
    """Start all services."""
    print_sep("Start Services")

    # Verify configuration first (must be done before cleanup to get port info)
    if not verify_env_config():
        sys.exit(1)

    # Clean up existing processes before starting (with detailed check)
    cleanup_existing_processes()

    # Start each service
    print("\n🚀 Starting all services...\n")

    success_count = 0
    for key in ["mcp", "outline", "chapter", "reviewer"]:
        if start_service(key):
            success_count += 1
        else:
            print(
                f"\n❌ Failed to start the following services: {SERVICES[key]['name']}"
            )
            print("Cleaning up services that were started...")
            stop_all()
            sys.exit(1)

    # Verify all services are running
    print("\n🔍 Verifying service status...\n")
    all_ok = True

    for key in ["mcp", "outline", "chapter", "reviewer"]:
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
    for key in reversed(["mcp", "outline", "chapter", "reviewer"]):
        stop_service(key)
    print("\n✅ All services have been stopped")


def get_test_cases():
    """Retrieve all test cases."""
    cases = []
    for item in TEST_CASES_DIR.iterdir():
        if (
            item.is_file()
            and item.suffix == ".json"
            and item.name != "test_case_loader.py"
        ):
            # Return without .json extension
            cases.append(item.stem)
    return sorted(cases)


def run_test_case(case_name, is_retry=False):
    """Run a single test case with timeout handling."""
    attempt = timeout_attempts.get(case_name, 0) + 1
    retry_text = f" (retry {attempt})" if is_retry else ""
    print_sep(f"Test: {case_name}{retry_text}")

    cmd = ["uv", "run", "book_orchestrator", case_name]
    orchestrator_proc = None
    log_file_handle = None

    try:
        # Use Popen to start orchestrator to track PID
        if log_dir:
            log_file = log_dir / f"orchestrator_{case_name}.log"
            log_file_handle = open(log_file, "w", encoding="utf-8")
            orchestrator_proc = subprocess.Popen(
                cmd,
                cwd=ROOT_DIR,
                stdout=log_file_handle,
                stderr=subprocess.STDOUT,
            )
        else:
            orchestrator_proc = subprocess.Popen(
                cmd,
                cwd=ROOT_DIR,
                stdout=sys.stdout,
                stderr=sys.stderr,
            )

        # Wait for process to complete with 4-hour timeout
        try:
            returncode = orchestrator_proc.wait(timeout=7200)

            if returncode == 0:
                print(f"\n✅ {case_name} test completed")
                # Reset timeout count
                if case_name in timeout_attempts:
                    del timeout_attempts[case_name]
                return "passed"
            else:
                print(f"\n❌ {case_name} test failed (exit code: {returncode})")
                return "failed"

        except subprocess.TimeoutExpired:
            # Record timeout count
            timeout_attempts[case_name] = attempt

            # Log to timeout file
            if TIMEOUT_LOG_FILE:
                with open(TIMEOUT_LOG_FILE, "a", encoding="utf-8") as f:
                    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    f.write(f"[{timestamp}] {case_name} - Timeout #{attempt} (>4 hours)\n")

            # Perform timeout cleanup
            handle_timeout_cleanup(orchestrator_proc, case_name, attempt)

            # Return timeout status
            if attempt >= 2:
                print(f"\n⏭️  {case_name} second timeout, will skip this test")
                return "timeout_skip"
            else:
                print(f"\n🔄 {case_name} first timeout, will retry")
                return "timeout_retry"

    except Exception as e:
        print(f"\n❌ {case_name} execution error: {e}")
        if orchestrator_proc and orchestrator_proc.poll() is None:
            kill_orchestrator_process(orchestrator_proc, case_name)
        return "failed"
    finally:
        if log_file_handle:
            log_file_handle.close()


def main():
    """Main entry point."""
    global TIMEOUT_LOG_FILE, FAST_MODE

    # Parse command line arguments
    parser = argparse.ArgumentParser(
        description="Run A2A Book Writing automated tests",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python test.py                    # Run all tests without logging
  python test.py --log              # Run all tests with logging enabled
  python test.py -l                 # Short form of --log
  python test.py -f                 # Fast mode (reduced wait times)
        """,
    )
    parser.add_argument(
        "--log",
        "-l",
        action="store_true",
        help="Enable logging of all server and orchestrator outputs to logs/ directory",
    )
    parser.add_argument(
        "--fast",
        "-f",
        action="store_true",
        help="Enable fast mode (reduce wait times for quick testing)",
    )

    args = parser.parse_args()

    # Set fast mode globally
    FAST_MODE = args.fast
    if FAST_MODE:
        print("\n⚡ Fast mode enabled - reduced wait times")

    print_sep("A2A Automated Tests")

    # Setup logging if requested
    if args.log:
        setup_logging()

    # Setup timeout log file
    timeout_log_dir = ROOT_DIR / "test_results"
    timeout_log_dir.mkdir(parents=True, exist_ok=True)
    TIMEOUT_LOG_FILE = timeout_log_dir / "timeout_tests.txt"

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
        test_count = 0
        i = 0
        while i < len(cases):
            case = cases[i]
            is_retry = case in timeout_attempts

            result = run_test_case(case, is_retry=is_retry)

            if result == "timeout_retry":
                # First timeout, restart services and retry
                print("\n🚀 Restarting services and retrying...")
                start_all()
                # Don't increment i, retry same test
                continue
            elif result == "timeout_skip":
                # Second timeout, restart services and skip
                print("\n🚀 Restarting services and skipping this test...")
                start_all()
                results[case] = "skipped"
                test_count += 1
                i += 1
            else:
                # Normal completion or failure
                results[case] = result
                test_count += 1
                i += 1

            # Restart server every 10 tests
            if test_count % 10 == 0 and i < len(cases):
                print(f"\n{'='*70}")
                print(f"🔄 Completed {test_count} tests, performing preventive service restart...")
                print(f"{'='*70}")
                stop_all()

                print("\n⏰ 3-minute break, forcing port cleanup to ensure resource release...")
                # First cleanup: immediate cleanup
                print("\n🔨 [1/3] First port cleanup...")
                force_clean_ports_aggressive()
                time.sleep(5 if FAST_MODE else 60)

                # Second cleanup
                print("\n🔨 [2/3] Second port cleanup...")
                force_clean_ports_aggressive()
                time.sleep(5 if FAST_MODE else 60)

                # Third cleanup
                print("\n🔨 [3/3] Third port cleanup...")
                force_clean_ports_aggressive()
                time.sleep(5 if FAST_MODE else 60)

                print("\n🚀 Starting service restart...")
                start_all()
                print("\n✅ Service restart complete, continuing tests...\n")
            elif result not in ["timeout_retry", "timeout_skip"]:
                time.sleep(5 if FAST_MODE else 70)  # Test interval

        # Output summary
        print_sep("Test Summary")
        passed = sum(1 for v in results.values() if v == "passed")
        failed = sum(1 for v in results.values() if v == "failed")
        skipped = sum(1 for v in results.values() if v == "skipped")
        total = len(results)

        print(f"\nTotal: {total} test(s)")
        print(f"Passed: {passed} ✅")
        print(f"Failed: {failed} ❌")
        print(f"Skipped (timeout): {skipped} ⏭️")

        print("\nDetailed results:")
        for case, status in results.items():
            if status == "passed":
                print(f"  {case}: ✅ Passed")
            elif status == "failed":
                print(f"  {case}: ❌ Failed")
            elif status == "skipped":
                print(f"  {case}: ⏭️ Skipped (timeout)")

        # Print log location if logging was enabled
        if log_dir:
            print(f"\n📝 All logs saved to: {log_dir.relative_to(ROOT_DIR)}")
            print(f"   - MCP Server: mcp_server.log")
            print(f"   - Outline Generator: outline_server.log")
            print(f"   - Chapter Writer: chapter_server.log")
            print(f"   - Book Reviewer: reviewer_server.log")
            print(f"   - Orchestrator runs: orchestrator_<test_case>.log")

        # Print timeout log location
        if TIMEOUT_LOG_FILE.exists():
            print(f"\n⏱️  Timeout log: {TIMEOUT_LOG_FILE.relative_to(ROOT_DIR)}")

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
