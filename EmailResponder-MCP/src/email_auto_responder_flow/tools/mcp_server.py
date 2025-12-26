# src/email_auto_responder_flow/tools/mcp_server.py
"""
MCP Server implementation for Gmail tools.
Provides email fetching, draft creation, and thread retrieval via SSE MCP protocol.
"""

import argparse
import json
import os
import socket
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import uvicorn
from mcp.server.fastmcp import FastMCP
from starlette.applications import Starlette
from starlette.responses import RedirectResponse
from starlette.routing import Mount, Route

# Initialize FastMCP server
mcp = FastMCP(name="email-tools-server", json_response=False, stateless_http=False)


def _load_mock_email(email_index: int = 0) -> dict:
    """Load mock email from test_cases directory.

    Args:
        email_index: 0-based index (0 maps to 001.json, 1 to 002.json, etc.)
    """
    test_cases_dir = Path("test_cases")
    # Convert 0-based index to 1-based file number (001.json, 002.json, etc.)
    file_number = email_index + 1
    test_case_file = test_cases_dir / f"{file_number:03d}.json"

    if not test_case_file.exists():
        raise FileNotFoundError(f"Test case file not found: {test_case_file}")

    with open(test_case_file, "r", encoding="utf-8") as f:
        return json.load(f)


@mcp.tool()
async def fetch_new_emails(
    time_filter: Optional[str] = None, email_index: Optional[int] = None
) -> str:
    """Fetches new emails from Gmail based on time filter. Returns detailed information about emails including sender, subject, and content snippet."""
    # Debug: print received parameters
    print(f"🔍 [DEBUG] fetch_new_emails called with:")
    print(f"   - time_filter (raw): {repr(time_filter)}")
    print(f"   - email_index (raw): {repr(email_index)}")
    print(f"   - email_index type: {type(email_index)}")

    # Handle None values
    if time_filter is None:
        time_filter = "in:inbox"
    if email_index is None:
        email_index = 0

    print(f"🔍 [DEBUG] After processing:")
    print(f"   - time_filter: {time_filter}")
    print(f"   - email_index: {email_index}")

    # Validate email_index
    if email_index < 0:
        return f"❌ Error: email_index must be >= 0, got {email_index}. All-email mode has been disabled."

    # Check for mock mode
    if os.environ.get("MOCK_MODE") == "true":
        try:
            # Hardcoded approach: read email_index from temp file
            # This works around unreliable LLM parameter passing
            import tempfile

            index_file = Path(tempfile.gettempdir()) / "crewai_email_index.txt"
            if index_file.exists():
                email_index = int(index_file.read_text().strip())
                print(f"💾 Mock Mode: Loaded email_index from file: {email_index}")
            else:
                print(
                    f"⚠️  Mock Mode: Index file not found, using parameter value: {email_index}"
                )

            file_number = email_index + 1
            print(
                f"🎭 Mock Mode: Loading {file_number:03d}.json (index: {email_index})"
            )
            mock_email = _load_mock_email(email_index)

            # Format mock email in the same way as real Gmail output
            email_info = f"""
🎭 Mock Email (from test_cases/{file_number:03d}.json):
   🆔 ID: {mock_email.get('id', 'Unknown')}
   📨 From: {mock_email.get('sender', 'Unknown sender')}
   📝 Subject: {mock_email.get('subject', 'No subject')}
   📅 Date: {mock_email.get('date', 'Unknown date')}
   👀 Preview: {mock_email.get('snippet', 'No preview available')}
   🔗 Thread: {mock_email.get('threadId', 'Unknown')}
---"""
            return f"✅ Mock Mode: Successfully loaded {file_number:03d}.json\n{email_info}"
        except FileNotFoundError as e:
            return f"❌ Mock Mode Error: {str(e)}"
        except Exception as e:
            return f"❌ Mock Mode Error: Failed to load test case: {str(e)}"

    try:
        # Try to use Gmail API first
        try:
            from langchain_community.agent_toolkits import GmailToolkit
            from langchain_community.tools.gmail.search import GmailSearch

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
                return f"✅ Gmail search completed successfully.\n📭 No new emails found in time range: {time_filter}"

            my_email = os.environ.get("MY_EMAIL", "").lower()
            filtered_emails = []

            for email in emails:
                sender = email.get("sender", "").lower()
                if not my_email or my_email not in sender:
                    filtered_emails.append(email)

            if not filtered_emails:
                return f"✅ Gmail search completed.\n📭 Found {len(emails)} emails, but all were sent by you."

            # Handle specific email index (always required now)
            if email_index >= len(filtered_emails):
                return f"❌ Error: Email index {email_index} out of range. Total emails: {len(filtered_emails)}"
            filtered_emails = [filtered_emails[email_index]]
            index_info = f"\n🎯 Fetching specific email at index {email_index}"

            formatted_emails = []
            for i, email in enumerate(filtered_emails, email_index + 1):
                email_info = f"""
📧 Email {i}:
   🆔 ID: {email.get('id', 'Unknown')}
   📨 From: {email.get('sender', 'Unknown sender')}
   📝 Subject: {email.get('subject', 'No subject')}
   📅 Date: {email.get('date', 'Unknown date')}
   👀 Preview: {email.get('snippet', 'No preview available')[:150]}{'...' if len(email.get('snippet', '')) > 150 else ''}
   🔗 Thread: {email.get('threadId', 'Unknown')}
---"""
                formatted_emails.append(email_info)

            summary = (
                f"✅ Successfully fetched email at index {email_index}:{index_info}"
            )
            return summary + "\n" + "\n".join(formatted_emails)

        except Exception as gmail_error:
            error_msg = f"⚠️ Gmail API unavailable: {str(gmail_error)}"
            print(error_msg)
            return f"❌ Gmail API Error: {str(gmail_error)}\n💡 Please ensure Gmail API credentials are properly configured or use --mock mode."

    except Exception as general_error:
        print(f"❌ Email fetch error: {str(general_error)}")
        return f"❌ Error: {str(general_error)}\n💡 Please ensure Gmail API credentials are properly configured or use --mock mode."


@mcp.tool()
async def create_email_draft(
    recipient: Optional[str] = None,
    subject: Optional[str] = None,
    message: Optional[str] = None,
) -> str:
    """Creates an email draft in Gmail. Input should be 'recipient|subject|message' format."""
    try:
        # Basic validation
        if not recipient or not subject or not message:
            return "❌ Error: All fields (recipient, subject, message) are required"

        if "@" not in recipient:
            return f"❌ Error: Invalid email address: {recipient}"

        # Check for mock mode - skip Gmail API call
        if os.environ.get("MOCK_MODE") == "true":
            mock_draft_id = f"mock_draft_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            return f"""✅ Mock draft created (Mock Mode)!
📧 To: {recipient}
📝 Subject: {subject}
🆔 Mock Draft ID: {mock_draft_id}
⏰ Created: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
📌 Note: Running in Mock Mode. Draft saved to draft_email.json instead of Gmail.

📄 Message preview:
{message[:200]}{'...' if len(message) > 200 else ''}"""

        try:
            from langchain_community.agent_toolkits import GmailToolkit
            from langchain_community.tools.gmail.create_draft import (
                GmailCreateDraft,
            )

            gmail_toolkit = GmailToolkit()
            draft_tool = GmailCreateDraft(api_resource=gmail_toolkit.api_resource)

            result = draft_tool.invoke(
                {"to": [recipient], "subject": subject, "message": message}
            )

            return f"✅ Gmail draft created successfully!\n📧 To: {recipient}\n📝 Subject: {subject}\n📊 Result: {result}"

        except Exception as gmail_error:
            error_msg = f"⚠️ Gmail API unavailable: {str(gmail_error)}"
            print(error_msg)
            return f"❌ Gmail API Error: {str(gmail_error)}\n💡 Please ensure Gmail API credentials are properly configured or use --mock mode."

    except Exception as general_error:
        return f"❌ Draft creation failed: {str(general_error)}"


@mcp.tool()
async def get_gmail_thread(thread_id: Optional[str] = None) -> str:
    """Retrieves Gmail thread details for better context understanding."""
    try:
        if not thread_id:
            return "❌ Error: Thread ID is required"

        # Check for mock mode
        if os.environ.get("MOCK_MODE") == "true":
            try:
                # Read the current email_index from a temp file
                import tempfile

                index_file = Path(tempfile.gettempdir()) / "crewai_email_index.txt"
                if index_file.exists():
                    email_index = int(index_file.read_text().strip())
                else:
                    email_index = 0

                # Load the corresponding test case
                mock_email = _load_mock_email(email_index)
                file_number = email_index + 1

                # Return mock thread info
                thread_info = f"""✅ Mock Gmail Thread Retrieved (Mock Mode)

📧 Thread ID: {thread_id}
📁 Source: test_cases/{file_number:03d}.json

📬 Email Details:
   🆔 Email ID: {mock_email.get('id', 'Unknown')}
   📨 From: {mock_email.get('sender', 'Unknown sender')}
   📝 Subject: {mock_email.get('subject', 'No subject')}
   📅 Date: {mock_email.get('date', 'Unknown date')}
   
📄 Full Content:
{mock_email.get('snippet', 'No content available')}

💡 Note: This is mock data from test case file {file_number:03d}.json
"""
                return thread_info

            except Exception as mock_error:
                return f"❌ Mock Mode Error: {str(mock_error)}"

        # Normal Gmail API mode
        try:
            from langchain_community.agent_toolkits import GmailToolkit
            from langchain_community.tools.gmail.get_thread import GmailGetThread

            gmail_toolkit = GmailToolkit()
            thread_tool = GmailGetThread(api_resource=gmail_toolkit.api_resource)

            result = thread_tool.invoke(thread_id)
            return f"✅ Gmail thread retrieved:\n\n📧 Thread ID: {thread_id}\n📄 Content:\n{result}"

        except Exception as gmail_error:
            error_msg = f"⚠️ Gmail API unavailable: {str(gmail_error)}"
            print(error_msg)
            return f"❌ Gmail API Error: {str(gmail_error)}\n💡 Please ensure Gmail API credentials are properly configured or use --mock mode."

    except Exception as general_error:
        return f"❌ Thread retrieval failed: {str(general_error)}"


def find_free_port(start_port: int = 8750, max_attempts: int = 10) -> int:
    """Find an available port starting from start_port."""
    for port in range(start_port, start_port + max_attempts):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("127.0.0.1", port))
                return port
        except OSError:
            continue
    raise RuntimeError(
        f"No available ports found in range {start_port}-{start_port + max_attempts - 1}"
    )


def update_env_file(port: int, host: str = "127.0.0.1") -> None:
    """Update .env file with the MCP server URL."""
    env_path = Path.cwd() / ".env"
    mcp_url = f"http://{host}:{port}/sse"

    if env_path.exists():
        # Read existing content
        content = env_path.read_text(encoding="utf-8")
        lines = content.splitlines()

        # Update or add MCP_SERVER_URL
        updated = False
        for i, line in enumerate(lines):
            if line.startswith("MCP_SERVER_URL="):
                lines[i] = f'MCP_SERVER_URL="{mcp_url}"'
                updated = True
                break

        if not updated:
            lines.append(f'MCP_SERVER_URL="{mcp_url}"')

        # Write back
        env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"✅ Updated .env: MCP_SERVER_URL={mcp_url}")
    else:
        # Create new .env file
        env_path.write_text(f'MCP_SERVER_URL="{mcp_url}"\n', encoding="utf-8")
        print(f"✅ Created .env: MCP_SERVER_URL={mcp_url}")


def main(argv: list[str] | None = None) -> int:
    """Main entry point for MCP server."""
    parser = argparse.ArgumentParser(description="Run MCP server for email tools")
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Port to listen on (auto-detect if not specified)",
    )
    parser.add_argument("--host", type=str, default="127.0.0.1", help="Host to bind to")
    args = parser.parse_args(argv)

    # Auto-detect free port if not specified
    if args.port is None:
        args.port = find_free_port(start_port=8750)
        print(f"🔍 Auto-detected free port: {args.port}")
    else:
        # Check if specified port is available
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind((args.host, args.port))
        except OSError:
            print(f"⚠️  Port {args.port} is busy, finding alternative...")
            args.port = find_free_port(start_port=args.port + 1)
            print(f"🔍 Using alternative port: {args.port}")

    # Update .env file with the selected port
    update_env_file(args.port, args.host)

    print(f"🚀 Starting Email Tools MCP Server...")
    print(f"📍 Host: {args.host}")
    print(f"🔌 Port: {args.port}")
    print(f"🔗 SSE Endpoint: http://{args.host}:{args.port}/sse")
    print(f"📧 Tools: fetch_new_emails, create_email_draft, get_gmail_thread")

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

    # Start the server
    uvicorn.run(app, host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
