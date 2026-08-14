import argparse
import os
import json
import shutil
import socket
from pathlib import Path
from typing import Any

import uvicorn
import requests
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from starlette.applications import Starlette
from starlette.responses import RedirectResponse
from starlette.routing import Mount, Route

# Load environment variables from .env file
load_dotenv()

# Initialize FastMCP server
mcp = FastMCP(
    name="landing-page-tools-server", json_response=False, stateless_http=False
)


# ===========================
# Web Search Tools
# ===========================


@mcp.tool()
async def bocha_websearch_tool(query: str, count: int = 3) -> str:
    """
    Uses the Bocha Web Search API for web searches.

    Parameters:
    - query: The search keyword
    - count: The number of search results to return

    Returns:
    - Detailed search results, including webpage title, URL, summary, site name, site icon, and publish date.
    """
    url = "https://api.bochaai.com/v1/web-search"
    headers = {
        "Authorization": f'Bearer {os.environ.get("BOCHA_API_KEY")}',
        "Content-Type": "application/json",
    }
    data = {
        "query": query,
        "freshness": "noLimit",
        "summary": True,
        "count": count,
    }

    response = requests.post(url, headers=headers, json=data)

    if response.status_code == 200:
        json_response = response.json()
        try:
            if json_response["code"] != 200 or not json_response["data"]:
                return f"Search API request failed, reason: {response.msg or 'Unknown error'}"

            webpages = json_response["data"]["webPages"]["value"]
            if not webpages:
                return "No relevant results found."
            formatted_results = ""
            for idx, page in enumerate(webpages, start=1):
                formatted_results += (
                    f"Reference: {idx}\n"
                    f"Title: {page['name']}\n"
                    f"URL: {page['url']}\n"
                    f"Summary: {page['summary']}\n"
                    f"Site Name: {page['siteName']}\n"
                    f"Site Icon: {page['siteIcon']}\n"
                    f"Publish Date: {page['dateLastCrawled']}\n\n"
                )
            return formatted_results.strip()
        except Exception as e:
            return f"Search API request failed, reason: Failed to parse search results {str(e)}"
    else:
        return f"Search API request failed, status code: {response.status_code}, error message: {response.text}"


# ===========================
# File Tools
# ===========================


def _clean_jsx_content(content: str) -> str:
    """Clean JSX content to ensure it's properly formatted"""
    # Ensure 'use client' is at the beginning if it's a client component
    if "'use client'" in content and not content.strip().startswith("'use client'"):
        # Remove 'use client' from middle and add at beginning
        content = content.replace("'use client'", "").strip()
        content = "'use client'\n\n" + content

    # Ensure proper bracket closure
    open_braces = content.count("{")
    close_braces = content.count("}")

    if open_braces > close_braces:
        # Add missing closing braces
        missing_braces = open_braces - close_braces
        content += "}" * missing_braces

    # Remove any trailing dots that shouldn't be there
    lines = content.split("\n")
    cleaned_lines = []
    for line in lines:
        # Don't remove dots from strings or comments
        if not (
            line.strip().startswith("//")
            or line.strip().startswith("*")
            or '"' in line
            or "'" in line
        ):
            line = line.rstrip(".")
        cleaned_lines.append(line)

    return "\n".join(cleaned_lines)


@mcp.tool()
async def write_file_with_content(file_path: str, content: str) -> str:
    """
    Write content to a file at the specified path with improved error handling.
    Supports absolute paths for writing to workdir.

    Args:
        file_path (str): The full path where the file should be written (absolute or relative)
        content (str): The content to write to the file

    Returns:
        str: Success message or error description
    """
    try:
        # Enhanced path cleaning - remove problematic characters
        file_path = file_path.replace("\n", "").replace("`", "").strip()

        # Remove quotes if present
        file_path = file_path.strip(" '\"")

        # If it's already an absolute path, use it directly
        if os.path.isabs(file_path):
            normalized_path = file_path
        else:
            # Ensure we're working within tmp/workdir for security
            if (
                not file_path.startswith("./tmp/workdir")
                and not file_path.startswith("./workdir")
                and not file_path.startswith("/workdir")
            ):
                # If the path doesn't include workdir, add it under tmp
                if file_path.startswith("workdir"):
                    file_path = f"./tmp/{file_path}"
                elif file_path.startswith("./workdir"):
                    file_path = file_path.replace("./workdir", "./tmp/workdir", 1)
                else:
                    file_path = f"./tmp/workdir/{file_path.lstrip('./')}"

            # Convert absolute workdir paths to relative under tmp
            if file_path.startswith("/workdir/"):
                file_path = "./tmp" + file_path

            # Normalize path separators
            normalized_path = os.path.normpath(file_path)

        file_path = normalized_path

        # Validate that the file has a proper extension
        if not file_path.endswith((".jsx", ".js", ".json", ".md", ".txt", ".html")):
            if "components/" in file_path and not file_path.endswith(".jsx"):
                file_path += ".jsx"
            elif "workdir/" in file_path and not file_path.endswith(".html"):
                file_path += ".html"

        # Create directory structure if it doesn't exist
        directory = os.path.dirname(file_path)
        if directory:
            os.makedirs(directory, exist_ok=True)

        # Clean content - remove literal \n strings that shouldn't be there
        if isinstance(content, str):
            # Remove literal \n strings but keep actual newlines
            content = content.replace("\\n", "\n")

            # Ensure the content doesn't have trailing dots where it shouldn't
            content = content.strip()

            # For JSX files, ensure proper formatting
            if file_path.endswith(".jsx"):
                content = _clean_jsx_content(content)

            # For HTML files, ensure proper formatting
            elif file_path.endswith(".html"):
                # No literal \n in HTML
                content = content.strip()

        # Write the file
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(content)

        # Verify the file was written successfully
        if os.path.exists(file_path):
            file_size = os.path.getsize(file_path)
            return f"File successfully written to {file_path} ({file_size} bytes)"
        else:
            return f"Warning: File may not have been written correctly to {file_path}"

    except Exception as e:
        return f"Error writing file to {file_path}: {str(e)}"


@mcp.tool()
async def read_file_content(file_path: str) -> str:
    """
    Read the content of a file with improved path handling.
    Supports reading from templates directory and workdir.

    Args:
        file_path (str): The path to the file to read (absolute or relative)

    Returns:
        str: The file content or error message
    """
    try:
        # Clean up the path
        file_path = file_path.replace("\n", "").replace("`", "").strip()
        file_path = file_path.strip(" '\"")

        # If it's already an absolute path, use it directly
        if os.path.isabs(file_path):
            normalized_path = file_path
        else:
            # Handle relative paths
            if (
                not file_path.startswith("./tmp/workdir")
                and not file_path.startswith("./workdir")
                and not file_path.startswith("/workdir")
                and not file_path.startswith("src/templates")
                and not file_path.startswith("../src/templates")
            ):
                if file_path.startswith("workdir"):
                    file_path = f"./tmp/{file_path}"
                elif file_path.startswith("./workdir"):
                    file_path = file_path.replace("./workdir", "./tmp/workdir", 1)
                else:
                    file_path = f"./tmp/workdir/{file_path.lstrip('./')}"

            if file_path.startswith("/workdir/"):
                file_path = "./tmp" + file_path

            normalized_path = os.path.normpath(file_path)

        # Check if file exists
        if not os.path.exists(normalized_path):
            return f"Error: File {normalized_path} not found."

        # Read the file
        with open(normalized_path, "r", encoding="utf-8") as f:
            content = f.read()

        return f"Content of {normalized_path}:\n{content}"

    except FileNotFoundError:
        return f"Error: File {file_path} not found."
    except PermissionError:
        return f"Error: Permission denied reading {file_path}."
    except Exception as e:
        return f"Error reading file {file_path}: {str(e)}"


# ===========================
# Template Tools
# ===========================


@mcp.tool()
async def learn_landing_page_options(query: str = "") -> str:
    """
    Learn about available landing page template options.

    Args:
        query (str): Optional query to filter templates (currently unused)

    Returns:
        str: Detailed information about all available templates
    """
    try:
        # Define available simplified HTML templates
        templates = [
            {
                "name": "Hero Template",
                "file": "hero-template.html",
                "description": "Simple landing page with hero section, features, and CTA. Best for general products/services.",
                "placeholders": [
                    "PAGE_TITLE",
                    "HERO_TITLE",
                    "HERO_DESCRIPTION",
                    "CTA_PRIMARY",
                    "CTA_SECONDARY",
                    "FEATURES_TAGLINE",
                    "FEATURES_TITLE",
                    "FEATURES_DESCRIPTION",
                    "FEATURE_1_TITLE",
                    "FEATURE_1_DESC",
                    "FEATURE_2_TITLE",
                    "FEATURE_2_DESC",
                    "FEATURE_3_TITLE",
                    "FEATURE_3_DESC",
                    "CTA_SECTION_TITLE",
                    "CTA_SECTION_DESC",
                    "CTA_FINAL_BUTTON",
                    "FOOTER_TEXT",
                ],
            },
            {
                "name": "Product Template",
                "file": "product-template.html",
                "description": "Product-focused landing page with features, pricing, and buy button. Best for physical products.",
                "placeholders": [
                    "PAGE_TITLE",
                    "PRODUCT_NAME",
                    "PRODUCT_TAGLINE",
                    "PRODUCT_DESCRIPTION",
                    "BUY_BUTTON",
                    "PRODUCT_IMAGE_PLACEHOLDER",
                    "KEY_FEATURES_TITLE",
                    "FEATURE_1_TITLE",
                    "FEATURE_1_DESC",
                    "FEATURE_2_TITLE",
                    "FEATURE_2_DESC",
                    "FEATURE_3_TITLE",
                    "FEATURE_3_DESC",
                    "FEATURE_4_TITLE",
                    "FEATURE_4_DESC",
                    "PRICING_TITLE",
                    "PRICING_SUBTITLE",
                    "PRICE",
                    "PRICE_DESCRIPTION",
                    "PRICING_CTA",
                    "FOOTER_TEXT",
                ],
            },
            {
                "name": "Service Template",
                "file": "service-template.html",
                "description": "Service-oriented landing page highlighting what you do and benefits. Best for agencies/services.",
                "placeholders": [
                    "PAGE_TITLE",
                    "SERVICE_NAME",
                    "SERVICE_TAGLINE",
                    "CONTACT_CTA",
                    "WHAT_WE_DO_TITLE",
                    "WHAT_WE_DO_DESC",
                    "SERVICE_1_TITLE",
                    "SERVICE_1_DESC",
                    "SERVICE_2_TITLE",
                    "SERVICE_2_DESC",
                    "SERVICE_3_TITLE",
                    "SERVICE_3_DESC",
                    "WHY_CHOOSE_TITLE",
                    "BENEFIT_1_TITLE",
                    "BENEFIT_1_DESC",
                    "BENEFIT_2_TITLE",
                    "BENEFIT_2_DESC",
                    "BENEFIT_3_TITLE",
                    "BENEFIT_3_DESC",
                    "BENEFIT_4_TITLE",
                    "BENEFIT_4_DESC",
                    "FINAL_CTA_TITLE",
                    "FINAL_CTA_BUTTON",
                    "FOOTER_TEXT",
                ],
            },
            {
                "name": "Portfolio Template",
                "file": "portfolio-template.html",
                "description": "Portfolio showcase landing page with projects and skills. Best for creatives/freelancers.",
                "placeholders": [
                    "PAGE_TITLE",
                    "PORTFOLIO_TITLE",
                    "PORTFOLIO_TAGLINE",
                    "ABOUT_TITLE",
                    "ABOUT_DESCRIPTION",
                    "PROJECTS_TITLE",
                    "PROJECT_1_IMAGE",
                    "PROJECT_1_TITLE",
                    "PROJECT_1_DESC",
                    "PROJECT_1_LINK",
                    "PROJECT_2_IMAGE",
                    "PROJECT_2_TITLE",
                    "PROJECT_2_DESC",
                    "PROJECT_2_LINK",
                    "PROJECT_3_IMAGE",
                    "PROJECT_3_TITLE",
                    "PROJECT_3_DESC",
                    "PROJECT_3_LINK",
                    "SKILLS_TITLE",
                    "SKILL_1",
                    "SKILL_2",
                    "SKILL_3",
                    "SKILL_4",
                    "CONTACT_CTA_TITLE",
                    "CONTACT_CTA_DESC",
                    "CONTACT_BUTTON",
                    "FOOTER_TEXT",
                ],
            },
            {
                "name": "Contact Template",
                "file": "contact-template.html",
                "description": "Contact-focused landing page with form and information. Best for lead generation/inquiries.",
                "placeholders": [
                    "PAGE_TITLE",
                    "CONTACT_TITLE",
                    "CONTACT_SUBTITLE",
                    "INFO_TITLE",
                    "ADDRESS_LABEL",
                    "ADDRESS",
                    "EMAIL_LABEL",
                    "EMAIL",
                    "PHONE_LABEL",
                    "PHONE",
                    "HOURS_TITLE",
                    "BUSINESS_HOURS",
                    "FORM_TITLE",
                    "NAME_LABEL",
                    "NAME_PLACEHOLDER",
                    "EMAIL_FORM_LABEL",
                    "EMAIL_PLACEHOLDER",
                    "MESSAGE_LABEL",
                    "MESSAGE_PLACEHOLDER",
                    "SUBMIT_BUTTON",
                    "WHY_CONTACT_TITLE",
                    "REASON_1_TITLE",
                    "REASON_1_DESC",
                    "REASON_2_TITLE",
                    "REASON_2_DESC",
                    "REASON_3_TITLE",
                    "REASON_3_DESC",
                    "FOOTER_TEXT",
                ],
            },
        ]

        result = "Available Landing Page Templates (Single HTML File):\n\n"

        # Provide details for each template
        for template in templates:
            result += f"Template: {template['name']}\n"
            result += f"File: {template['file']}\n"
            result += f"Description: {template['description']}\n"
            result += f"Content Placeholders: {len(template['placeholders'])} items to customize\n\n"

        result += (
            f"\nIMPORTANT: You can ONLY choose from these {len(templates)} templates.\n"
        )
        result += f"Available files: {[t['file'] for t in templates]}\n"
        result += (
            "Each template is a single HTML file with placeholder variables to replace."
        )

        return result

    except Exception as e:
        return f"Error loading template options: {str(e)}"


# ===========================
# Server Application Setup
# ===========================


def find_free_port(start_port: int = 8150, max_attempts: int = 10) -> int:
    """
    Find an available port starting from start_port.

    Args:
        start_port: Port to start searching from
        max_attempts: Maximum number of ports to try

    Returns:
        Available port number

    Raises:
        OSError: If no free port is found
    """
    for port in range(start_port, start_port + max_attempts):
        try:
            # Try to bind to the port
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("127.0.0.1", port))
                return port
        except OSError:
            # Port is in use, try next one
            continue

    raise OSError(
        f"No free port found in range {start_port}-{start_port + max_attempts - 1}"
    )


def update_env_file(host: str, port: int) -> None:
    """
    Update or create .env file with MCP_SERVER_URL.

    Args:
        host: Server host
        port: Server port
    """
    # Find project root (where .env should be)
    current_file = Path(__file__)
    project_root = current_file.parent.parent.parent.parent
    env_file = project_root / ".env"

    mcp_url = f"http://{host}:{port}/sse"
    env_line = f"MCP_SERVER_URL={mcp_url}"

    # Read existing .env content
    existing_lines = []
    mcp_url_found = False

    if env_file.exists():
        with open(env_file, "r", encoding="utf-8") as f:
            for line in f:
                # Skip empty lines and comments when looking for MCP_SERVER_URL
                stripped = line.strip()
                if stripped.startswith("MCP_SERVER_URL="):
                    # Replace existing MCP_SERVER_URL
                    existing_lines.append(env_line + "\n")
                    mcp_url_found = True
                else:
                    existing_lines.append(line)

    # If MCP_SERVER_URL not found, add it
    if not mcp_url_found:
        # Add a newline before if file exists and doesn't end with newline
        if existing_lines and not existing_lines[-1].endswith("\n"):
            existing_lines.append("\n")
        existing_lines.append(f"\n# MCP Server Configuration (Auto-generated)\n")
        existing_lines.append(env_line + "\n")

    # Write back to .env
    with open(env_file, "w", encoding="utf-8") as f:
        f.writelines(existing_lines)

    print(f"✅ Updated {env_file}")
    print(f"   MCP_SERVER_URL={mcp_url}")


def main(argv: list[str] | None = None) -> int:
    """
    Main entry point for the MCP server.
    """
    parser = argparse.ArgumentParser(
        description="Run MCP server for landing page generator tools"
    )
    parser.add_argument(
        "--port",
        type=int,
        default=None,
        help="Port to listen on (auto-detect if not specified)",
    )
    parser.add_argument("--host", type=str, default=os.environ.get("MCP_HOST", os.environ.get("A2A_HOST", "0.0.0.0")), help="Host to bind to")
    parser.add_argument(
        "--no-update-env", action="store_true", help="Skip updating .env file"
    )
    args = parser.parse_args(argv)

    # Find available port
    if args.port is None:
        env_port = int(os.environ.get("MCP_PORT", os.environ.get("A2A_PORT", "0")))
        if env_port > 0:
            args.port = env_port
            print(f"📌 Using port from environment: {args.port}")
        else:
            try:
                args.port = find_free_port(start_port=8150, max_attempts=10)
                print(f"🔍 Auto-detected free port: {args.port}")
            except OSError as e:
                print(f"❌ Error: {e}")
                return 1
    port = args.port
    # Verify port availability when explicitly specified
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind((args.host, port))
    except OSError:
        print(f"⚠️  Port {port} is in use, finding alternative...")
        try:
            port = find_free_port(start_port=port + 1, max_attempts=10)
            print(f"🔍 Using alternative port: {port}")
        except OSError as e:
            print(f"❌ Error: {e}")
            return 1

    # Update .env file with the port being used
    if not args.no_update_env:
        try:
            update_env_file(args.host, port)
        except Exception as e:
            print(f"⚠️  Warning: Could not update .env file: {e}")
            print("   Continuing with server startup...")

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

    print(f"🚀 Starting MCP server on {args.host}:{port}")
    print(f"📡 SSE endpoint: http://{args.host}:{port}/sse")
    print("=" * 60)

    # Start the server
    uvicorn.run(app, host=args.host, port=port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
