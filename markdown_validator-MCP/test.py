import subprocess
import sys
import time
import socket
import os
from pathlib import Path


def wait_for_port(host: str, port: int, timeout: float = 30.0) -> None:
    """Wait for the TCP port to open or timeout"""
    start = time.time()
    while True:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return
        except OSError:
            if time.time() - start > timeout:
                raise TimeoutError(f"Timeout waiting for {host}:{port}")
            time.sleep(0.2)


def run_tests():
    # MCP server configuration
    repo_root = Path(__file__).resolve().parent
    host = os.environ.get("MCP_HOST", "127.0.0.1")

    # Build the MCP server start command (without specifying a port so it auto-detects)
    server_cmd = [
        sys.executable,
        "src/markdown_validator/tools/mcp_server.py",
        "--host",
        host,
    ]

    # Use the port explicitly defined in the environment variable if provided
    if "MCP_PORT" in os.environ:
        port = int(os.environ["MCP_PORT"])
        server_cmd.extend(["--port", str(port)])
        print(f"📌 Using port from environment: {port}")

    # Start the MCP server
    print(f"🚀 Starting MCP server: {' '.join(server_cmd)}")
    server_proc = subprocess.Popen(server_cmd, cwd=str(repo_root))

    try:
        # Wait for the server to start and refresh the configuration
        print(f"⏳ Waiting for MCP server to start...")
        time.sleep(24)  # Give the server time to start and update the .env file

        # Detect the actual port (read from the .env file)
        actual_port = 8150  # Default port
        env_file = Path(".env")
        if env_file.exists():
            try:
                with open(env_file, "r", encoding="utf-8") as f:
                    for line in f:
                        if line.strip().startswith("MCP_SERVER_URL="):
                            updated_url = line.strip().split("=", 1)[1].strip('"')
                            # Parse the URL to extract the port: http://127.0.0.1:8150/sse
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

        # Wait for the actual port to become ready
        print(f"⏳ Waiting for MCP server to be ready at {host}:{actual_port}...")
        wait_for_port(host, actual_port, timeout=30)
        print(f"✅ MCP server is ready at http://{host}:{actual_port}")

        # Update environment variables to ensure consistency
        os.environ["MCP_SERVER_URL"] = f"http://{host}:{actual_port}/sse"
        print(f"🔗 Using MCP server URL: {os.environ['MCP_SERVER_URL']}")
        print()

        # Run the test cases
        test_cases_dir = Path("test_cases")
        all_md_files = sorted(test_cases_dir.glob("*.md"))
        # Exclude README files
        md_files = [
            f for f in all_md_files if f.name not in ["README.md", "README-zh.md"]
        ]

        if not md_files:
            print("No markdown files found in test_cases directory")
            return

        print(f"Found {len(md_files)} test files\n")

        for i, md_file in enumerate(md_files, 1):
            print(f"{'='*60}")
            print(f"Test {i}/{len(md_files)}: {md_file}")
            print(f"{'='*60}")

            cmd = ["uv", "run", "src/markdown_validator/main.py", str(md_file)]

            try:
                result = subprocess.run(cmd)
                print(f"\n✓ Test completed (Exit code: {result.returncode})")
            except Exception as e:
                print(f"\n✗ Error: {e}")

    except Exception as e:
        print(f"\n❌ Error during test execution: {e}")
        print("Tests may have been interrupted or failed to connect to MCP server")

    finally:
        # Gracefully shut down the MCP server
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
        print("🎉 Done.")


if __name__ == "__main__":
    run_tests()
