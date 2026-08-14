"""Post Reviewer A2A Server - Entry Point"""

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

from a2a_servers.post_reviewer.agent import PostReviewerAgent
from a2a_servers.post_reviewer.agent_executor import PostReviewerExecutor
from shared.server_config import (
    find_free_port,
    update_env_file,
    construct_server_url,
    is_port_available,
)

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class OpenTelemetryMiddleware(BaseHTTPMiddleware):
    """Middleware to extract and set OpenTelemetry context from HTTP headers."""

    async def dispatch(self, request, call_next):
        # Extract trace context from HTTP headers
        carrier = dict(request.headers)
        extracted_context = extract(carrier)
        
        # Log trace context extraction for debugging
        if 'traceparent' in carrier:
            logger.debug(f"[Trace] Extracted traceparent: {carrier['traceparent'][:50]}...")
        else:
            logger.debug("[Trace] No traceparent header in request")

        # Attach the context for this request
        token = otel_context.attach(extracted_context)
        try:
            response = await call_next(request)
            return response
        except Exception as e:
            # Ensure context is maintained even during exceptions
            logger.error(f"[Trace] Request failed but context maintained: {e}")
            raise
        finally:
            # Always detach context, even in error cases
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
    """Start the Post Reviewer A2A agent server."""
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
            default_port = 10003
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
            streaming=False,  # AutoGen structured output doesn't support streaming
            push_notifications=False,
        )

        # Define agent skill
        skill = AgentSkill(
            id="shakespeare_x_post_review",
            name="Shakespeare X Post Quality Review",
            description=(
                "Reviews and validates Shakespeare-style X posts against strict quality criteria. "
                "Checks character count (200-280), emoji presence (none allowed), "
                "1-3-1 structure format, Shakespearean style authenticity, "
                "and sarcastic/playful tone. Uses MCP validation tools to provide "
                "detailed feedback for iterative improvement. Returns structured "
                "validation result with pass/fail status and actionable feedback."
            ),
            tags=["quality-review", "validation", "x-post", "shakespeare"],
            examples=[
                "Validate a Shakespeare X post for all quality criteria",
                "Check if post meets character count and structure requirements",
                "Provide feedback on Shakespearean style and tone improvements",
            ],
        )

        # Construct server URL
        agent_host_url = construct_server_url(host, port, os.getenv("HOST_OVERRIDE"))
        if not agent_host_url.endswith("/"):
            agent_host_url += "/"

        # Update .env file with the actual URL
        if not no_update_env:
            try:
                update_env_file("POST_REVIEWER_URL", f"http://{host}:{port}")
            except Exception as e:
                logger.warning(f"⚠️  Could not update .env file: {e}")
                logger.warning(
                    f"   You may need to manually set POST_REVIEWER_URL=http://{host}:{port}"
                )

        # Create the AgentCard
        agent_card = AgentCard(
            name="Shakespeare X Post Reviewer",
            description=(
                "Expert quality validation agent for Shakespeare-style X posts. "
                "Performs comprehensive validation against multiple criteria: "
                "1) Character count (200-280), 2) No emojis, 3) 1-3-1 structure format, "
                "4) Authentic Shakespearean language (thou, thy, dost, hath), "
                "5) Sarcastic and playful tone. Uses MCP validation tools "
                "(character_counter, emoji_detector, structure_validator, "
                "style_detector, tone_analyzer) to provide detailed, actionable feedback. "
                "Essential for the self-evaluation loop to ensure high-quality output."
            ),
            url=agent_host_url,
            version="1.0.0",
            default_input_modes=PostReviewerAgent.SUPPORTED_CONTENT_TYPES,
            default_output_modes=PostReviewerAgent.SUPPORTED_CONTENT_TYPES,
            capabilities=capabilities,
            skills=[skill],
        )

        # Create the request handler
        request_handler = DefaultRequestHandler(
            agent_executor=PostReviewerExecutor(),
            task_store=InMemoryTaskStore(),
        )

        # Build the A2A server application
        server = A2AStarletteApplication(
            agent_card=agent_card, http_handler=request_handler
        )

        # Add OpenTelemetry middleware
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
