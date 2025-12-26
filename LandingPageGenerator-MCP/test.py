#!/usr/bin/env python3
"""
Test runner for landing page generator.
Runs all test cases in test_cases directory sequentially.
"""

import os
import sys
import json
import subprocess
import time
import socket
import argparse
from pathlib import Path
from datetime import datetime


def wait_for_port(host: str, port: int, timeout: float = 30.0) -> None:
    """Wait for TCP port to open or timeout"""
    start = time.time()
    while True:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return
        except OSError:
            if time.time() - start > timeout:
                raise TimeoutError(f"Timeout waiting for {host}:{port}")
            time.sleep(0.2)


log_dir = None  # Global variable for log directory
server_proc = None  # Global variable for server process
FAST_MODE = False  # Fast mode flag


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


def force_clean_port(port):
    """Force clean specified port"""
    pids = check_port_usage(port)
    if pids:
        print(f"  🔨 Cleaning port {port}: {len(pids)} process(es)")
        for pid in pids:
            try:
                subprocess.run(["kill", "-9", pid], capture_output=True, timeout=1)
            except:
                pass
        time.sleep(2)
        return len(pids)
    return 0


def stop_mcp_server():
    """Stop MCP server"""
    global server_proc
    if server_proc and server_proc.poll() is None:
        print("\n🛑 Stopping MCP server...")
        server_proc.terminate()
        try:
            server_proc.wait(timeout=10)
            print("✅ MCP server stopped successfully")
        except subprocess.TimeoutExpired:
            print("⚠️  MCP server did not stop gracefully, forcing termination...")
            server_proc.kill()
            print("🔴 MCP server forcefully terminated")
        server_proc = None


def start_mcp_server(repo_root, host):
    """Start MCP server"""
    global server_proc

    # Build MCP server start command (without specifying a port, let the server auto-detect)
    server_cmd = [
        "uv",
        "run",
        "mcp_server",
        "--host",
        host,
    ]

    # If the environment variable explicitly specifies a port, use that port
    if "MCP_PORT" in os.environ:
        port = int(os.environ["MCP_PORT"])
        server_cmd.extend(["--port", str(port)])
        print(f"📌 Using port from environment: {port}")

    # Start MCP server
    print(f"🚀 Starting MCP server: {' '.join(server_cmd)}")
    server_proc = subprocess.Popen(server_cmd, cwd=str(repo_root))

    # Wait for server to start and update configuration
    print(f"⏳ Waiting for MCP server to start...")
    time.sleep(3 if FAST_MODE else 24)

    # Detect actual port (read from .env file)
    actual_port = 8150  # default port
    env_file = repo_root / ".env"

    if env_file.exists():
        try:
            with open(env_file, "r", encoding="utf-8") as f:
                for line in f:
                    if line.strip().startswith("MCP_SERVER_URL="):
                        updated_url = line.strip().split("=", 1)[1].strip('"')
                        if "://" in updated_url and ":" in updated_url.split("://")[1]:
                            try:
                                url_parts = updated_url.split("://")[1].split("/")
                                host_port = url_parts[0]
                                if ":" in host_port:
                                    actual_port = int(host_port.split(":")[1])
                                    print(
                                        f"📝 Detected MCP server port from .env: {actual_port}"
                                    )
                            except (ValueError, IndexError):
                                print(
                                    f"⚠️  Could not parse port from URL: {updated_url}"
                                )
                        break
        except Exception as e:
            print(f"⚠️  Could not read .env file: {e}")
    else:
        print(f"⚠️  .env file not found, using default port: {actual_port}")

    # Wait for actual port to be ready
    print(f"⏳ Waiting for MCP server to be ready at {host}:{actual_port}...")
    wait_for_port(host, actual_port, timeout=30)
    print(f"✅ MCP server is ready at http://{host}:{actual_port}")

    # Update environment variables to ensure consistency
    os.environ["MCP_SERVER_URL"] = f"http://{host}:{actual_port}/sse"
    print(f"🔗 Using MCP server URL: {os.environ['MCP_SERVER_URL']}")
    print()

    return actual_port


def setup_logging():
    """Setup logging directory structure."""
    global log_dir
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_dir = Path(__file__).parent / "logs" / f"test_run_{timestamp}"
    log_dir.mkdir(parents=True, exist_ok=True)
    print(f"\n📝 Logging enabled")
    print(f"   Log directory: {log_dir.relative_to(Path(__file__).parent)}")
    return log_dir


def get_test_cases():
    """Get all JSON test cases from test_cases directory"""
    script_dir = Path(__file__).resolve().parent
    test_cases_dir = script_dir / "test_cases"
    if not test_cases_dir.exists():
        print("❌ test_cases directory not found")
        return []

    json_files = list(test_cases_dir.glob("*.json"))
    return sorted(json_files)


def run_test_case(test_case_path, timeout_counts, repo_root, host, actual_port):
    """Run a single test case with timeout handling.

    Args:
        test_case_path: Path to test case file
        timeout_counts: Dictionary tracking timeout counts per test case
        repo_root: Root directory of the repository
        host: MCP server host
        actual_port: MCP server port

    Returns:
        tuple: (success: bool, should_retry: bool)
    """
    print(f"\n🚀 Running test case: {test_case_path.name}")
    print("=" * 60)

    start_time = time.time()
    case_name = test_case_path.stem

    # Read test case info
    try:
        with open(test_case_path, "r") as f:
            test_data = json.load(f)
        print(f"📝 Name: {test_data.get('name', 'Unknown')}")
        print(f"📄 Description: {test_data.get('description', 'No description')}")
        print("-" * 60)
    except Exception as e:
        print(f"⚠️  Could not read test case info: {e}")

    # Run the test
    cmd = ["uv", "run", "landing_page_crew", "-t", str(test_case_path)]

    # Use Popen to track orchestrator PID for explicit process control
    log_handle = None
    try:
        if log_dir:
            log_file = log_dir / f"{test_case_path.stem}.log"
            log_handle = open(log_file, "w", encoding="utf-8")
            proc = subprocess.Popen(
                cmd,
                cwd=repo_root,
                stdout=log_handle,
                stderr=subprocess.STDOUT,
                text=True,
            )
        else:
            proc = subprocess.Popen(
                cmd,
                cwd=repo_root,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                text=True,
            )

        # Wait for process with timeout
        try:
            returncode = proc.wait(timeout=7200)  # 2 hour timeout
            duration = time.time() - start_time

            if log_handle:
                log_handle.close()
                log_handle = None

            if returncode == 0:
                print(f"\n✅ Test case completed successfully in {duration:.2f}s")
                return True, False
            else:
                print(f"\n❌ Test case failed with exit code {returncode}")
                return False, False

        except subprocess.TimeoutExpired:
            # Manually kill orchestrator process by PID
            print(
                f"\n⏱️  {case_name} timed out after 2 hours, terminating orchestrator process (PID: {proc.pid})..."
            )

            try:
                proc.terminate()
                proc.wait(timeout=5)
                print(f"  ✅ Orchestrator process gracefully terminated")
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=2)
                print(f"  ⚠️  Orchestrator process forcefully terminated")

            if log_handle:
                log_handle.close()
                log_handle = None

            raise

    except subprocess.TimeoutExpired:
        timeout_counts[case_name] = timeout_counts.get(case_name, 0) + 1
        current_count = timeout_counts[case_name]

        print(
            f"\n⏱️  {case_name} test timed out after 2 hours (timeout #{current_count})"
        )

        timeout_file = repo_root / "test_results" / "timeout_log.txt"
        timeout_file.parent.mkdir(parents=True, exist_ok=True)
        with open(timeout_file, "a", encoding="utf-8") as f:
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            f.write(
                f"[{timestamp}] {case_name} - Timeout #{current_count} (>2 hours)\n"
            )

        print("\n🛑 Stopping MCP server...")
        stop_mcp_server()

        print("⏰ 3-minute break, forcing port cleanup to ensure resource release...")
        for i in range(1, 4):
            print(f"\n🔨 [{i}/3] Port cleanup round {i}...")
            force_clean_port(actual_port)
            time.sleep(5 if FAST_MODE else 60)

        print("\n🚀 Restarting MCP server...")
        start_mcp_server(repo_root, host)

        if current_count == 1:
            print(f"\n🔄 Will retry {case_name} test case...\n")
            return False, True
        else:
            print(f"\n⚠️  {case_name} second timeout, skipping this test case\n")
            return False, False

    except Exception as e:
        print(f"\n❌ Error running test case: {e}")
        if log_handle:
            try:
                log_handle.close()
            except:
                pass
        return False, False


def main():
    """Main test runner"""
    global FAST_MODE

    # Parse command line arguments
    parser = argparse.ArgumentParser(
        description="Landing Page Generator Test Runner",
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
        help="Enable logging of test outputs to logs/ directory",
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

    print("🧪 Simplified HTML Landing Page Generator Test Runner")
    print("=" * 50)

    # Setup logging if requested
    if args.log:
        setup_logging()

    # MCP server configuration
    repo_root = Path(__file__).resolve().parent
    host = os.environ.get("MCP_HOST", "127.0.0.1")

    try:
        # Get all test cases first
        test_cases = get_test_cases()

        if not test_cases:
            print("❌ No test cases found")
            return 1

        print(f"📋 Found {len(test_cases)} test cases:")
        for i, case in enumerate(test_cases, 1):
            print(f"  {i}. {case.name}")
        print()

        # Start MCP server
        actual_port = start_mcp_server(repo_root, host)

        # Run all test cases with periodic server restart
        results = {}
        timeout_counts = {}
        test_count = 0
        i = 0

        while i < len(test_cases):
            test_case = test_cases[i]
            success, should_retry = run_test_case(
                test_case, timeout_counts, repo_root, host, actual_port
            )

            if should_retry:
                # Timeout and need retry, don't move index
                continue

            # Record result
            results[test_case.stem] = success
            test_count += 1
            i += 1  # Move to next test case

            # Restart server every 30 tests
            if test_count % 30 == 0 and i < len(test_cases):
                print(f"\n{'='*70}")
                print(
                    f"🔄 Completed {test_count} tests, performing preventive service restart..."
                )
                print(f"{'='*70}")
                stop_mcp_server()

                print(
                    "\n⏰ 3-minute break, forcing port cleanup to ensure resource release..."
                )
                # First cleanup: immediate cleanup
                print("\n🔨 [1/3] First port cleanup...")
                force_clean_port(actual_port)
                time.sleep(5 if FAST_MODE else 60)

                # Second cleanup: after 1 minute
                print("\n🔨 [2/3] Second port cleanup...")
                force_clean_port(actual_port)
                time.sleep(5 if FAST_MODE else 60)

                # Third cleanup: after 2 minutes
                print("\n🔨 [3/3] Third port cleanup...")
                force_clean_port(actual_port)
                time.sleep(5 if FAST_MODE else 60)

                print("\n🚀 Starting service restart...")
                actual_port = start_mcp_server(repo_root, host)
                print("\n✅ Service restart complete, continuing tests...\n")
            else:
                time.sleep(
                    30
                )  # Test interval - 30 seconds to ensure trace is fully written and system resources are released

        # Summary
        print("\n" + "=" * 60)
        print("📊 TEST SUMMARY")
        print("=" * 60)
        passed = sum(1 for v in results.values() if v)
        total = len(results)
        print(f"✅ Passed: {passed}")
        print(f"❌ Failed: {total - passed}")
        print(f"📈 Total: {total}")

        print("\nDetailed results:")
        for case, success in results.items():
            status = "✅ Passed" if success else "❌ Failed"
            print(f"  {case}: {status}")

        # Print log location if logging was enabled
        if log_dir:
            print(f"\n📝 All logs saved to: {log_dir.relative_to(repo_root)}")

        if passed == total:
            print("\n🎉 All tests passed!")
            return 0
        else:
            print(f"\n⚠️  {total - passed} test(s) failed")
            return 1

    except Exception as e:
        print(f"\n❌ Error during test execution: {e}")
        print("Tests may have been interrupted or failed to connect to MCP server")
        return 1

    finally:
        # Gracefully shut down MCP server
        stop_mcp_server()
        print("🎉 Done.")


if __name__ == "__main__":
    sys.exit(main())
