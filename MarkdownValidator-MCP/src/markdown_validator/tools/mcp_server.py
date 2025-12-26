import argparse
import os
import socket
from pathlib import Path
from typing import Any

import uvicorn
from mcp.server.fastmcp import FastMCP
from pymarkdown.api import PyMarkdownApi, PyMarkdownApiException
from starlette.applications import Starlette
from starlette.responses import RedirectResponse
from starlette.routing import Mount, Route

# Initialize FastMCP server with specific configuration for tool exposure
mcp = FastMCP(
    name="markdown-validator-server", json_response=False, stateless_http=False
)


@mcp.tool()
async def markdown_validation_tool(file_path: str) -> str:
    """
    A tool to review files for markdown syntax errors.

    Parameters:
    - file_path: The path to the markdown file to be reviewed.

    Returns:
    - validation_results: A formatted string of validation results or summary.
    """
    try:
        if not os.path.exists(file_path):
            return "Error: The provided file path does not exist."

        # Perform the markdown scan
        scan_result = PyMarkdownApi().scan_path(file_path.strip())

        # Always return formatted scan results
        return _format_scan_result(scan_result)

    except PyMarkdownApiException as this_exception:
        return f"API Exception: {str(this_exception)}"


def _format_scan_result(scan_result) -> str:
    """
    Format the PyMarkdownApi scan result.

    Parameters:
    - scan_result: The result from the PyMarkdownApi scan.

    Returns:
    - A formatted string summarizing the issues found or a simple success message.
    """
    if not scan_result.scan_failures:
        return "No markdown validation issues found."

    # Format only essential information
    output = []
    for failure in scan_result.scan_failures:
        output.append(
            f"File: {failure.scan_file}, Line: {failure.line_number}, "
            f"Rule: {failure.rule_id} ({failure.rule_name}) - {failure.rule_description}"
        )

    return "\n".join(output)


def _find_free_port(start_port: int = 8150, max_attempts: int = 100) -> int:
    """
    Find an available port starting from start_port.

    Parameters:
    - start_port: The port to start searching from
    - max_attempts: Maximum number of ports to try

    Returns:
    - An available port number
    """
    for port in range(start_port, start_port + max_attempts):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("127.0.0.1", port))
                return port
        except OSError:
            continue
    raise RuntimeError(
        f"Could not find an available port in range {start_port}-{start_port + max_attempts}"
    )


def _update_env_file(host: str, port: int) -> None:
    """
    Update or create MCP_SERVER_URL in .env file.

    Parameters:
    - host: The server host
    - port: The server port
    """
    project_root = Path(__file__).parent.parent.parent.parent
    env_file = project_root / ".env"

    mcp_server_url = f"http://{host}:{port}/sse"

    # Read existing .env content
    env_lines = []
    mcp_url_found = False

    if env_file.exists():
        with open(env_file, "r", encoding="utf-8") as f:
            for line in f:
                if line.strip().startswith("MCP_SERVER_URL="):
                    env_lines.append(f'MCP_SERVER_URL="{mcp_server_url}"\n')
                    mcp_url_found = True
                else:
                    env_lines.append(line)

    # If MCP_SERVER_URL not found, append it
    if not mcp_url_found:
        if env_lines and not env_lines[-1].endswith("\n"):
            env_lines.append("\n")
        env_lines.append(f'MCP_SERVER_URL="{mcp_server_url}"\n')

    # Write back to .env
    with open(env_file, "w", encoding="utf-8") as f:
        f.writelines(env_lines)

    print(f"✅ Updated .env file: MCP_SERVER_URL={mcp_server_url}")


def main(argv: list[str] | None = None) -> int:
    """
    Main entry point for the MCP server.
    """
    parser = argparse.ArgumentParser(
        description="Run MCP server for markdown validation tools"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Port to listen on (default: auto-detect)",
    )
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host to bind to")
    args = parser.parse_args(argv)

    # Find an available port if not specified
    if args.port is None:
        args.port = _find_free_port(start_port=8150)
        print(f"🔍 Auto-detected available port: {args.port}")

    # Update .env file with the selected port
    try:
        _update_env_file(args.host, args.port)
    except Exception as e:
        print(f"⚠️  Warning: Could not update .env file: {e}")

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

    print(f"🚀 Starting MCP server on {args.host}:{args.port}")
    print(f"📡 MCP SSE endpoint: http://{args.host}:{args.port}/sse")

    # Start the server
    uvicorn.run(app, host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
