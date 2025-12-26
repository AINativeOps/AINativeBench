#!/usr/bin/env python
"""
Test script to process all emails in the inbox.
Gets the total count of emails and processes each one individually by calling main.py.
Automatically manages MCP server lifecycle.
"""

import argparse
import os
import sys
import subprocess
import socket
import time
from datetime import datetime
from pathlib import Path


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


def get_total_email_count(
    time_filter: str = "in:inbox", mock_mode: bool = False
) -> int:
    """
    Get the total count of emails in the inbox.

    Args:
        time_filter: Gmail search query (default: "in:inbox")
        mock_mode: If True, count test case files instead of Gmail emails

    Returns:
        Total count of emails (excluding self-sent emails) or test case files
    """
    # In mock mode, count test case files
    if mock_mode:
        test_cases_dir = Path("test_cases")
        if not test_cases_dir.exists():
            print("❌ test_cases directory not found")
            return 0

        # Match files like 001.json, 002.json, ..., 100.json
        test_files = []
        for i in range(1, 101):  # 001 to 100
            test_file = test_cases_dir / f"{i:03d}.json"
            if test_file.exists():
                test_files.append(test_file)

        total_count = len(test_files)
        print(
            f"🎭 Mock Mode: Found {total_count} test case files (001.json - {total_count:03d}.json)"
        )
        return total_count

    try:
        # Try to use Gmail API
        from langchain_community.agent_toolkits import GmailToolkit
        from langchain_community.tools.gmail.search import GmailSearch

        print(f"🔍 Searching for emails with filter: {time_filter}")

        gmail_toolkit = GmailToolkit()
        search_tool = GmailSearch(api_resource=gmail_toolkit.api_resource)
        # Use max_results to fetch more emails (default is only 10)
        emails = search_tool.invoke(
            {
                "query": time_filter,
                "max_results": 100,  # Increase from default 10 to 100
            }
        )

        if not emails:
            print("📭 No emails found.")
            return 0

        # Filter out emails sent by the user
        my_email = os.environ.get("MY_EMAIL", "").lower()
        filtered_emails = []

        for email in emails:
            sender = email.get("sender", "").lower()
            if not my_email or my_email not in sender:
                filtered_emails.append(email)

        total_count = len(filtered_emails)
        print(f"📊 Total emails found: {len(emails)}")
        print(f"📊 Emails from others: {total_count}")

        return total_count

    except Exception as e:
        print(f"⚠️ Gmail API unavailable: {str(e)}")
        print(
            "💡 Please ensure Gmail API credentials are properly configured or use --mock mode"
        )
        return 0  # No emails available without Gmail API


def process_all_emails(time_filter: str = "in:inbox", mock_mode: bool = False):
    """
    Process all emails by calling main.py for each email index.
    Automatically manages MCP server lifecycle.

    Args:
        time_filter: Gmail search query (default: "in:inbox")
        mock_mode: If True, process test cases instead of Gmail emails
    """
    # MCP server configuration
    repo_root = Path(__file__).resolve().parent
    host = os.environ.get("MCP_HOST", "127.0.0.1")

    # Set MOCK_MODE environment variable before starting MCP server
    # This way the MCP server subprocess will inherit this environment variable
    if mock_mode:
        os.environ["MOCK_MODE"] = "true"
        print("🎭 Setting MOCK_MODE environment variable for MCP server")

    # Build MCP server start command (without specifying a port, let the server auto-detect)
    server_cmd = [
        sys.executable,
        "src/email_auto_responder_flow/tools/mcp_server.py",
        "--host",
        host,
    ]

    # If the environment variable explicitly specifies a port, use that port
    if "MCP_PORT" in os.environ:
        port = int(os.environ["MCP_PORT"])
        server_cmd.extend(["--port", str(port)])
        print(f"📌 Using port from environment: {port}")

    # ============================================================
    # Start MCP server (start only once during the entire batch process)
    # ============================================================
    print(f"🚀 Starting MCP server: {' '.join(server_cmd)}")
    server_proc = subprocess.Popen(server_cmd, cwd=str(repo_root))

    try:
        # MCP server will remain running throughout the entire batch process
        # Wait for the server to start and update the configuration
        print(f"⏳ Waiting for MCP server to start...")
        time.sleep(2)

        # Detect the actual port (read from .env file)
        actual_port = 8750
        env_file = Path(".env")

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

        # Wait for the actual port to be ready
        print(f"⏳ Waiting for MCP server to be ready at {host}:{actual_port}...")
        wait_for_port(host, actual_port, timeout=30)
        print(f"✅ MCP server is ready at http://{host}:{actual_port}")

        # Update environment variables to ensure consistency
        os.environ["MCP_SERVER_URL"] = f"http://{host}:{actual_port}/sse"
        print(f"🔗 Using MCP server URL: {os.environ['MCP_SERVER_URL']}")
        print()

        # Start email batch processing
        print("=" * 60)
        print("📧 Email Auto Responder - Batch Processing")
        if mock_mode:
            print("🎭 Running in MOCK MODE")
        print("=" * 60)
        print(f"⏰ Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print()

        # Get total email count
        total_emails = get_total_email_count(time_filter, mock_mode)

        if total_emails == 0:
            print("✅ No emails to process.")
            return

        print()
        print(f"🚀 Starting to process {total_emails} emails...")
        print("💡 MCP server will remain running throughout the entire batch process")
        print()

        # ============================================================
        # Batch processing loop - MCP server remains running, won't restart
        # ============================================================
        success_count = 0
        failed_count = 0

        for email_index in range(total_emails):
            print("-" * 60)
            print(
                f"📬 Processing email {email_index + 1}/{total_emails} (index: {email_index})"
            )
            print("-" * 60)

            try:
                # Call main.py with the email index
                cmd = [
                    sys.executable,
                    "src/email_auto_responder_flow/main.py",
                    "--email-index",
                    str(email_index),
                ]

                # Add --mock flag if in mock mode
                if mock_mode:
                    cmd.append("--mock")

                # Prepare environment variables for subprocess
                # Copy current environment and ensure MOCK_MODE is set if needed
                env = os.environ.copy()
                if mock_mode:
                    env["MOCK_MODE"] = "true"

                # Note: email_index is passed to MCP server via temporary file written by main.py
                # Environment variables are not used because MCP server is a separate process and cannot see main.py's environment variables

                result = subprocess.run(
                    cmd,
                    env=env,  # Pass environment variables to subprocess
                    capture_output=False,  # Show output in real-time
                    text=True,
                    check=True,
                )

                print(f"✅ Email {email_index + 1} processed successfully")
                success_count += 1

            except subprocess.CalledProcessError as e:
                print(
                    f"❌ Email {email_index + 1} failed with error code: {e.returncode}"
                )
                failed_count += 1
            except Exception as e:
                print(f"❌ Email {email_index + 1} failed with error: {str(e)}")
                failed_count += 1

            print()

        # Summary
        print("=" * 60)
        print("📊 Batch Processing Summary")
        print("=" * 60)
        print(f"✅ Successfully processed: {success_count}/{total_emails}")
        print(f"❌ Failed: {failed_count}/{total_emails}")
        print(f"⏰ Completed at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 60)

    except Exception as e:
        print(f"\n❌ Error during test execution: {e}")
        print("Tests may have been interrupted or failed to connect to MCP server")

    finally:
        # ============================================================
        # Shut down MCP server (only after all emails are processed)
        # ============================================================
        if server_proc and server_proc.poll() is None:
            print("\n🛑 Stopping MCP server (after processing all emails)...")
            server_proc.terminate()
            try:
                server_proc.wait(timeout=10)
                print("✅ MCP server stopped successfully")
            except subprocess.TimeoutExpired:
                print("⚠️  MCP server did not stop gracefully, forcing termination...")
                server_proc.kill()
                print("🔴 MCP server forcefully terminated")
        print("🎉 Done.")


if __name__ == "__main__":
    # Load environment variables
    from dotenv import load_dotenv

    load_dotenv()

    # Parse command line arguments
    parser = argparse.ArgumentParser(description="Batch process emails")
    parser.add_argument(
        "--no-mock",
        action="store_true",
        help="Disable mock mode - use Gmail API instead of test_cases",
    )
    parser.add_argument(
        "--time-filter",
        type=str,
        default="in:inbox",
        help="Gmail search query (default: in:inbox)",
    )

    args = parser.parse_args()

    # Default to mock mode unless --no-mock is specified
    mock_mode = not args.no_mock

    # Process all emails with specified filter
    process_all_emails(time_filter=args.time_filter, mock_mode=mock_mode)
