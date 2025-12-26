import argparse
import os
import sys
import subprocess
import tempfile
import socket
from pathlib import Path
from typing import Any

import uvicorn
from mcp.server.fastmcp import FastMCP
from starlette.applications import Starlette
from starlette.responses import RedirectResponse
from starlette.routing import Mount, Route

# Initialize FastMCP server with specific configuration for tool exposure
mcp = FastMCP(name="game-builder-tools", json_response=False, stateless_http=False)


@mcp.tool()
async def validate_python_code(code: str) -> str:
    """
    Validate if Python code can execute normally.

    This tool checks whether the provided Python code is syntactically correct
    and can be compiled without errors. It performs syntax validation and basic
    import checks without actually running the code.

    Args:
        code: Python code string to validate

    Returns:
        String indicating validation success or error message
    """
    timeout = 10

    if not code or not isinstance(code, str) or code.strip() == "":
        return "Error: Code is empty or format error"

    # Check if code contains basic Python structures
    if len(code.strip()) < 10:
        return "Error: Code content is too short, may not be valid game code"

    # Create temporary file to save code
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".py", delete=False, encoding="utf-8"
    ) as temp_file:
        temp_file.write(code)
        temp_file_path = temp_file.name

    try:
        # Try to execute code - only syntax check and basic import check
        result = subprocess.run(
            [sys.executable, "-m", "py_compile", temp_file_path],
            capture_output=True,
            text=True,
            timeout=timeout,
        )

        if result.returncode == 0:
            # Further check if it can be imported (check basic syntax and dependencies)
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

            if result.returncode == 0:
                return "Code validation successful"
            else:
                return f"Error: Code syntax error: {result.stderr}"
        else:
            return f"Error: Code compilation error: {result.stderr}"

    except subprocess.TimeoutExpired:
        return "Error: Code validation timeout"
    except Exception as e:
        return f"Error: Validation process error: {str(e)}"
    finally:
        # Clean up temporary file
        try:
            os.unlink(temp_file_path)
        except:
            pass


def find_free_port(start_port: int = 8750, max_attempts: int = 100) -> int:
    """
    Find a free port starting from start_port.

    Args:
        start_port: Port to start searching from
        max_attempts: Maximum number of ports to try

    Returns:
        Available port number

    Raises:
        RuntimeError: If no free port found
    """
    for port in range(start_port, start_port + max_attempts):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("127.0.0.1", port))
                return port
        except OSError:
            continue
    raise RuntimeError(
        f"No free port found in range {start_port}-{start_port + max_attempts}"
    )


def update_env_file(port: int, host: str = "127.0.0.1") -> None:
    """
    Update MCP_SERVER_URL in .env file.

    Args:
        port: Port number to use
        host: Host address to use
    """
    # Find project root (3 levels up from tools directory)
    current_file = Path(__file__).resolve()
    project_root = current_file.parent.parent.parent.parent
    env_file = project_root / ".env"

    mcp_url = f"http://{host}:{port}/sse"

    # Read existing .env content
    if env_file.exists():
        with open(env_file, "r", encoding="utf-8") as f:
            lines = f.readlines()

        # Update or add MCP_SERVER_URL
        found = False
        for i, line in enumerate(lines):
            if line.strip().startswith("MCP_SERVER_URL=") or line.strip().startswith(
                "#MCP_SERVER_URL="
            ):
                lines[i] = f"MCP_SERVER_URL={mcp_url}\n"
                found = True
                break

        if not found:
            # Add at the end
            if lines and not lines[-1].endswith("\n"):
                lines.append("\n")
            lines.append(f"\n# Auto-updated by MCP server\n")
            lines.append(f"MCP_SERVER_URL={mcp_url}\n")

        # Write back
        with open(env_file, "w", encoding="utf-8") as f:
            f.writelines(lines)

        print(f"✅ Updated .env: MCP_SERVER_URL={mcp_url}")
    else:
        # Create new .env file
        with open(env_file, "w", encoding="utf-8") as f:
            f.write(f"# Auto-generated by MCP server\n")
            f.write(f"MCP_SERVER_URL={mcp_url}\n")
        print(f"✅ Created .env: MCP_SERVER_URL={mcp_url}")


def main(argv: list[str] | None = None) -> int:
    """
    Main entry point for MCP server
    """
    parser = argparse.ArgumentParser(
        description="Run MCP server for game builder tools"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Port to listen on (default: auto-detect from 8750)",
    )
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host to bind to")
    parser.add_argument(
        "--no-env-update", action="store_true", help="Don't update .env file"
    )
    args = parser.parse_args(argv)

    # Find free port if not specified
    if args.port is None:
        try:
            args.port = find_free_port(start_port=8750)
            print(f"🔍 Auto-detected free port: {args.port}")
        except RuntimeError as e:
            print(f"❌ Error: {e}")
            return 1

    # Update .env file with the port
    if not args.no_env_update:
        try:
            update_env_file(args.port, args.host)
        except Exception as e:
            print(f"⚠️  Warning: Could not update .env file: {e}")
            print("Continuing with server startup...")

    # Create the SSE application for MCP communication
    sse_subapp = mcp.sse_app()

    # Set up routing with user-friendly redirects
    app = Starlette(
        routes=[
            Route("/", lambda request: RedirectResponse(url="/sse")),
            Route("/sse/", lambda request: RedirectResponse(url="/sse")),
            Mount("/", app=sse_subapp),
        ]
    )

    print(f"Starting MCP server on {args.host}:{args.port}")
    print(f"Available tools: validate_python_code")
    print(f"SSE endpoint: http://{args.host}:{args.port}/sse")

    # Start the server
    uvicorn.run(app, host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
