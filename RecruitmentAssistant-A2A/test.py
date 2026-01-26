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
fast_mode = False  # Fast mode flag for quick testing


# Time intervals configuration
class TimeConfig:
    """Time intervals for normal and fast modes"""

    def __init__(self, fast=False):
        if fast:
            # Fast mode: significantly reduced intervals
            self.test_interval = 5  # Between tests
            self.port_cleanup_wait = 10  # Between port cleanups
            self.service_start_wait_mcp = 8  # MCP server startup
            self.service_start_wait_crew = 10  # Crew startup
            self.process_terminate_wait = 3  # After killing processes
            self.port_cleanup_after = 1  # After port cleanup
        else:
            # Normal mode: conservative intervals
            self.test_interval = 30  # Between tests
            self.port_cleanup_wait = 60  # Between port cleanups
            self.service_start_wait_mcp = 24  # MCP server startup
            self.service_start_wait_crew = 30  # Crew startup
            self.process_terminate_wait = 10  # After killing processes
            self.port_cleanup_after = 2  # After port cleanup


time_config = TimeConfig(fast=False)  # Default to normal mode

# Global variables for ports (will be set by reload_config)
MCP_PORT = 8150
JOB_ANALYSIS_PORT = 10001
CANDIDATE_EVALUATION_PORT = 10002
INTERVIEW_COMMUNICATION_PORT = 10003

# Services configuration for Recruitment Platform
SERVICES = {
    "mcp": {
        "cmd": ["uv", "run", "mcp_server", "--no-update-env"],
        "name": "MCP Server",
    },
    "job_analysis": {
        "cmd": ["uv", "run", "job_analysis_server", "--no-update-env"],
        "name": "Job Analysis Crew",
    },
    "candidate_evaluation": {
        "cmd": ["uv", "run", "candidate_evaluation_server", "--no-update-env"],
        "name": "Candidate Evaluation Crew",
    },
    "interview_communication": {
        "cmd": ["uv", "run", "interview_communication_server", "--no-update-env"],
        "name": "Interview Communication Crew",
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
    global MCP_PORT, JOB_ANALYSIS_PORT, CANDIDATE_EVALUATION_PORT, INTERVIEW_COMMUNICATION_PORT

    # Reload .env file (override existing env vars)
    load_dotenv(override=True)

    # Read actual ports from .env (or use defaults)
    MCP_PORT = get_port_from_url(os.getenv("MCP_SERVER_URL"), 8150)
    JOB_ANALYSIS_PORT = get_port_from_url(os.getenv("JOB_ANALYSIS_SERVER_URL"), 10001)
    CANDIDATE_EVALUATION_PORT = get_port_from_url(
        os.getenv("CANDIDATE_EVALUATION_SERVER_URL"), 10002
    )
    INTERVIEW_COMMUNICATION_PORT = get_port_from_url(
        os.getenv("INTERVIEW_COMMUNICATION_SERVER_URL"), 10003
    )

    # Update SERVICES with current ports
    SERVICES["mcp"]["port"] = MCP_PORT
    SERVICES["job_analysis"]["port"] = JOB_ANALYSIS_PORT
    SERVICES["candidate_evaluation"]["port"] = CANDIDATE_EVALUATION_PORT
    SERVICES["interview_communication"]["port"] = INTERVIEW_COMMUNICATION_PORT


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
        JOB_ANALYSIS_PORT,
        CANDIDATE_EVALUATION_PORT,
        INTERVIEW_COMMUNICATION_PORT,
    ]
    port_names = [
        "MCP Server",
        "Job Analysis",
        "Candidate Evaluation",
        "Interview Communication",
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
        time.sleep(time_config.port_cleanup_after)  # Wait for system cleanup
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
        ("job_analysis_server", "Job Analysis Crew", JOB_ANALYSIS_PORT),
        (
            "candidate_evaluation_server",
            "Candidate Evaluation Crew",
            CANDIDATE_EVALUATION_PORT,
        ),
        (
            "interview_communication_server",
            "Interview Communication Crew",
            INTERVIEW_COMMUNICATION_PORT,
        ),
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
        time.sleep(time_config.process_terminate_wait)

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

        wait_seconds = (
            time_config.service_start_wait_mcp
            if key == "mcp"
            else time_config.service_start_wait_crew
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
    print(
        f"  MCP_SERVER_URL: {os.getenv('MCP_SERVER_URL', 'Not set')} (Port: {MCP_PORT})"
    )
    print(
        f"  JOB_ANALYSIS_SERVER_URL: {os.getenv('JOB_ANALYSIS_SERVER_URL', 'Not set')} (Port: {JOB_ANALYSIS_PORT})"
    )
    print(
        f"  CANDIDATE_EVALUATION_SERVER_URL: {os.getenv('CANDIDATE_EVALUATION_SERVER_URL', 'Not set')} (Port: {CANDIDATE_EVALUATION_PORT})"
    )
    print(
        f"  INTERVIEW_COMMUNICATION_SERVER_URL: {os.getenv('INTERVIEW_COMMUNICATION_SERVER_URL', 'Not set')} (Port: {INTERVIEW_COMMUNICATION_PORT})"
    )

    # Warn if ports are not standard
    if MCP_PORT != 8150:
        print(f"⚠️  MCP Server using non-standard port: {MCP_PORT} (default: 8150)")
    if JOB_ANALYSIS_PORT != 10001:
        print(
            f"⚠️  Job Analysis Crew using non-standard port: {JOB_ANALYSIS_PORT} (default: 10001)"
        )
    if CANDIDATE_EVALUATION_PORT != 10002:
        print(
            f"⚠️  Candidate Evaluation Crew using non-standard port: {CANDIDATE_EVALUATION_PORT} (default: 10002)"
        )
    if INTERVIEW_COMMUNICATION_PORT != 10003:
        print(
            f"⚠️  Interview Communication Crew using non-standard port: {INTERVIEW_COMMUNICATION_PORT} (default: 10003)"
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

    # Start services
    print("🚀 Starting all services...\n")
    failed_services = []

    for key in [
        "mcp",
        "job_analysis",
        "candidate_evaluation",
        "interview_communication",
    ]:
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

    for key in [
        "mcp",
        "job_analysis",
        "candidate_evaluation",
        "interview_communication",
    ]:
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
        ["mcp", "job_analysis", "candidate_evaluation", "interview_communication"]
    ):
        stop_service(key)
    print("\n✅ All services have been stopped")


def get_test_cases():
    """Retrieve all test cases using TestCaseLoader."""
    import sys

    sys.path.insert(0, str(ROOT_DIR))
    from test_cases.test_case_loader import TestCaseLoader

    loader = TestCaseLoader(TEST_CASES_DIR)
    return loader.list_test_cases()


def run_test_case(case_name, timeout_counts):
    """Run a single test case with timeout handling.

    Args:
        case_name: Name of the test case
        timeout_counts: Dictionary tracking timeout counts per test case

    Returns:
        tuple: (success: bool, should_retry: bool)
    """
    print_sep(f"Test: {case_name}")

    cmd = ["uv", "run", "recruitment_orchestrator", case_name]

    # Use Popen to track orchestrator PID for explicit process control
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

        # Wait for process with timeout
        try:
            returncode = proc.wait(timeout=7200)  # 2 hour timeout

            if log_handle:
                log_handle.close()
                log_handle = None

            if returncode == 0:
                print(f"\n✅ {case_name} test completed")
                return True, False
            else:
                print(f"\n❌ {case_name} test failed (exit code: {returncode})")
                return False, False

        except subprocess.TimeoutExpired:
            # Manually kill orchestrator process by PID
            print(
                f"\n⏱️  {case_name} timed out after 2 hours, terminating orchestrator process (PID: {proc.pid})..."
            )

            try:
                # Try graceful termination first
                proc.terminate()
                proc.wait(timeout=5)
                print(f"  ✅ Orchestrator process gracefully terminated")
            except subprocess.TimeoutExpired:
                # Force kill if needed
                proc.kill()
                proc.wait(timeout=2)
                print(f"  ⚠️  Orchestrator process forcefully terminated")

            if log_handle:
                log_handle.close()
                log_handle = None

            raise  # Re-raise to trigger timeout handling below

    except subprocess.TimeoutExpired:
        # Record timeout count
        timeout_counts[case_name] = timeout_counts.get(case_name, 0) + 1
        current_count = timeout_counts[case_name]

        print(f"\n⏱️  {case_name} test timed out after 2 hours (timeout #{current_count})")

        # Log timeout
        timeout_file = ROOT_DIR / "test_results" / "timeout_log.txt"
        timeout_file.parent.mkdir(parents=True, exist_ok=True)
        with open(timeout_file, "a", encoding="utf-8") as f:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            f.write(f"[{timestamp}] {case_name} - Timeout #{current_count} (>2 hours)\n")

        # Stop all services (by port)
        print("\n🛑 Stopping servers...")
        stop_all()

        # Clean ports multiple times
        wait_desc = "3-minute break" if not fast_mode else "Quick cleanup"
        print(f"⏰ {wait_desc}, forcing port cleanup to ensure resource release...")
        for i in range(1, 4):
            print(f"\n🔨 [{i}/3] Port cleanup round {i}...")
            force_clean_ports_aggressive()
            time.sleep(time_config.port_cleanup_wait)

        # Restart services
        print("\n🚀 Restarting servers...")
        start_all()

        if current_count == 1:
            # First timeout, retry
            print(f"\n🔄 Will retry {case_name} test case...\n")
            return False, True
        else:
            # Second timeout, skip
            print(f"\n⚠️  {case_name} second timeout, skipping this test case\n")
            return False, False

    except Exception as e:
        print(f"\n❌ {case_name} execution error: {e}")
        if log_handle:
            try:
                log_handle.close()
            except:
                pass
        return False, False


def main():
    """Main entry point."""
    # Parse command line arguments
    parser = argparse.ArgumentParser(
        description="Run A2A Recruitment Platform automated tests",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""\nExamples:
  python test.py                    # Run all tests (normal mode, no logging)
  python test.py --log              # Run all tests with logging enabled
  python test.py --fast             # Run all tests in fast mode (reduced wait times)
  python test.py -l -f              # Run with both logging and fast mode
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
        help="Enable fast mode with reduced wait times for quick testing",
    )

    args = parser.parse_args()

    # Enable fast mode if requested
    global fast_mode, time_config
    if args.fast:
        fast_mode = True
        time_config = TimeConfig(fast=True)
        print("⚡ Fast mode enabled - using reduced wait times")

    print_sep("A2A Automated Tests")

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
                # Timeout and need retry, don't move index
                continue

            # Record result
            results[case] = success
            test_count += 1
            i += 1  # Move to next test case

            # Restart server every 30 tests
            if test_count % 30 == 0 and i < len(cases):
                print(f"\n{'='*70}")
                print(f"🔄 Completed {test_count} tests, performing preventive service restart...")
                print(f"{'='*70}")
                stop_all()

                wait_desc = "3-minute break" if not fast_mode else "Quick cleanup"
                print(f"\n⏰ {wait_desc}, forcing port cleanup to ensure resource release...")
                # First cleanup: immediate cleanup
                print("\n🔨 [1/3] First port cleanup...")
                force_clean_ports_aggressive()
                time.sleep(time_config.port_cleanup_wait)

                # Second cleanup
                print("\n🔨 [2/3] Second port cleanup...")
                force_clean_ports_aggressive()
                time.sleep(time_config.port_cleanup_wait)

                # Third cleanup
                print("\n🔨 [3/3] Third port cleanup...")
                force_clean_ports_aggressive()
                time.sleep(time_config.port_cleanup_wait)

                print("\n🚀 Starting service restart...")
                start_all()
                print("\n✅ Service restart complete, continuing tests...\n")
            else:
                time.sleep(
                    time_config.test_interval
                )  # Test interval - ensure trace is fully written and system resources are released

        # Output summary
        print_sep("Test Summary")
        passed = sum(1 for v in results.values() if v)
        total = len(results)

        print(f"\nTotal: {total} test(s)")
        print(f"Passed: {passed} ✅")
        print(f"Failed: {total - passed} ❌")

        print("\nDetailed results:")
        for case, passed in results.items():
            status = "✅ Passed" if passed else "❌ Failed"
            print(f"  {case}: {status}")

        # Print log location if logging was enabled
        if log_dir:
            print(f"\n📝 All logs saved to: {log_dir.relative_to(ROOT_DIR)}")
            print(f"   - MCP Server: mcp_server.log")
            print(f"   - Job Analysis Crew: job_analysis_server.log")
            print(f"   - Candidate Evaluation Crew: candidate_evaluation_server.log")
            print(
                f"   - Interview Communication Crew: interview_communication_server.log"
            )
            print(f"   - Orchestrator runs: orchestrator_<test_case>.log")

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
