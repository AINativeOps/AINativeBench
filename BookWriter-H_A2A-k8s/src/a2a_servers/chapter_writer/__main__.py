"""Chapter Writer A2A Server - Layer 1: Server Entry Point

This module initializes the A2A server with Chapter Writer capabilities.
"""

import logging
import os
import sys
from pathlib import Path

import click
import uvicorn

from shared import otel_filter  # noqa: F401 - suppress noisy dequeue_event spans

from a2a.server.apps.jsonrpc.starlette_app import A2AStarletteApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from starlette.middleware.base import BaseHTTPMiddleware
from opentelemetry import context as otel_context
from opentelemetry.propagate import extract
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentSkill,
)
from dotenv import load_dotenv

# Add parent directories to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from a2a_servers.chapter_writer.agent import ChapterWriterAgent
from a2a_servers.chapter_writer.agent_executor import ChapterWriterExecutor
from shared.server_config import (
    find_free_port,
    update_env_file,
    construct_server_url,
    is_port_available,
)

# Load environment variables from .env file
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class OpenTelemetryMiddleware(BaseHTTPMiddleware):
    """Middleware to extract and set OpenTelemetry context from HTTP headers."""

    async def dispatch(self, request, call_next):
        # Extract trace context from HTTP headers (W3C Trace Context)
        carrier = dict(request.headers)
        extracted_context = extract(carrier)
        parent_obs_id = request.headers.get("x-langfuse-parent-observation-id")
        
        # Log trace propagation
        if 'traceparent' in carrier:
            logger.debug(f"[Trace] Extracted traceparent: {carrier['traceparent'][:50]}...")

        # Attach the context for this request
        token = otel_context.attach(extracted_context)
        parent_token = None
        if parent_obs_id:
            try:
                from contextvars import ContextVar
                _UPSTREAM_OBS = ContextVar("langfuse_upstream_obs", default=None)
                parent_token = _UPSTREAM_OBS.set(parent_obs_id)
            except Exception:
                pass
        try:
            response = await call_next(request)
            return response
        except Exception as e:
            logger.error(f"[Trace] Request failed but context maintained: {e}")
            raise
        finally:
            if parent_token is not None:
                _UPSTREAM_OBS.reset(parent_token)
            otel_context.detach(token)
            logger.debug("[Trace] Context detached")


class MissingAPIKeyError(Exception):
    """Exception raised when required API keys are missing."""

    pass


@click.command()
@click.option("--host", "host", default=os.environ.get("A2A_HOST", "0.0.0.0"), help="Host to bind to")
@click.option(
    "--port",
    "port",
    default=None,
    type=int,
    help="Port to bind to (auto-detect if not specified)",
)
@click.option(
    "--no-update-env", "no_update_env", is_flag=True, help="Do not update .env file"
)
def main(host: str, port: int, no_update_env: bool):
    """Start the Chapter Writer A2A agent server.

    Args:
        host: The host address to bind to
        port: The port number to listen on
        no_update_env: Whether to skip updating .env file
    """
    try:
        # Validate required environment variables
        if not os.getenv("OPENAI_API_KEY"):
            raise MissingAPIKeyError(
                "OPENAI_API_KEY environment variable not set. "
                "Please set it in your .env file or environment."
            )

        if not os.getenv("MCP_SERVER_URL"):
            logger.warning(
                "MCP_SERVER_URL not set, using default: http://127.0.0.1:8150/sse"
            )

        # Auto-detect free port if not specified
        if port is None:
            port = int(os.environ.get("A2A_PORT", "0"))
            if port > 0 and is_port_available(port):
                logger.info(f"✅ Using A2A_PORT={port}")
            else:
                port = 0
        if port == 0:
            port = None
        if port is None:
            default_port = 10002
            if is_port_available(default_port):
                port = default_port
                logger.info(f"✅ Using default port: {port}")
            else:
                logger.warning(
                    f"⚠️  Port {default_port} is occupied, searching for alternative..."
                )
                try:
                    port = find_free_port(
                        start_port=default_port + 1, max_attempts=100, step=1
                    )
                    logger.info(f"🔍 Auto-detected available port: {port}")
                except RuntimeError as e:
                    logger.error(f"❌ Error: {e}")
                    sys.exit(1)

        # Define agent capabilities
        capabilities = AgentCapabilities(
            streaming=False,  # CrewAI doesn't support streaming
            push_notifications=False,
        )

        # Define agent skill
        skill = AgentSkill(
            id="chapter_writing",
            name="Chapter Writing",
            description=(
                "Writes comprehensive, well-researched book chapters based on outlines and descriptions. "
                "Each chapter is researched thoroughly and written to approximately 3000 words with proper "
                "structure, examples, and engaging content. Uses MCP tools for web search, quality analysis, "
                "word counting, and markdown formatting. Produces publication-ready chapter content."
            ),
            tags=[
                "book-writing",
                "chapter-writing",
                "research",
                "content-creation",
                "writing",
            ],
            examples=[
                "Write a chapter about AI trends in healthcare",
                "Create a chapter on Python web frameworks",
                "Write a detailed chapter about blockchain consensus mechanisms",
                "Develop a chapter on remote work communication strategies",
            ],
        )

        # Construct server URL (respect HOST_OVERRIDE if set)
        agent_host_url = construct_server_url(host, port, os.getenv("HOST_OVERRIDE"))
        if not agent_host_url.endswith("/"):
            agent_host_url += "/"

        # Update .env file with the actual URL (unless disabled)
        if not no_update_env:
            try:
                update_env_file("CHAPTER_WRITER_URL", f"http://{host}:{port}")
            except Exception as e:
                logger.warning(f"⚠️  Could not update .env file: {e}")
                logger.warning(
                    f"   You may need to manually set CHAPTER_WRITER_URL=http://{host}:{port}"
                )

        # Create the AgentCard
        agent_card = AgentCard(
            name="Book Chapter Writer",
            description=(
                "Expert chapter writing agent that produces comprehensive, well-researched book chapters. "
                "Combines research and writing capabilities to create engaging content that matches the "
                "book outline and goals. Each chapter includes proper structure, examples, and detailed "
                "explanations targeted at approximately 3000 words. Uses web search for current information, "
                "quality analysis tools to ensure standards are met, and markdown formatting for professional "
                "output. Supports concurrent chapter writing for efficient book production."
            ),
            url=agent_host_url,
            version="1.0.0",
            default_input_modes=ChapterWriterAgent.SUPPORTED_CONTENT_TYPES,
            default_output_modes=ChapterWriterAgent.SUPPORTED_CONTENT_TYPES,
            capabilities=capabilities,
            skills=[skill],
        )

        # Create the request handler
        request_handler = DefaultRequestHandler(
            agent_executor=ChapterWriterExecutor(),
            task_store=InMemoryTaskStore(),
        )

        # Build the A2A server application
        server = A2AStarletteApplication(
            agent_card=agent_card, http_handler=request_handler
        )

        # Add OpenTelemetry middleware to extract trace context from HTTP headers
        app = server.build()
        app.add_middleware(OpenTelemetryMiddleware)

        # Log startup information
        logger.info(f"{'='*60}")
        logger.info(f"Starting {agent_card.name} v{agent_card.version}")
        logger.info(f"{'='*60}")
        logger.info(f"Server URL: {agent_host_url}")
        logger.info(f"Listening on {host}:{port}")
        logger.info(
            f"MCP Server: {os.getenv('MCP_SERVER_URL', 'http://127.0.0.1:8150/sse')}"
        )
        logger.info(f"{'='*60}")

        # Run the server
        uvicorn.run(app, host=host, port=port)

    except MissingAPIKeyError as e:
        logger.error(f"Configuration Error: {e}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Server startup failed: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
