"""Interview Communication A2A Server - Layer 1: Server Entry Point

Starts the A2A HTTP server for Interview Communication service.
Run with: uv run interview_communication_server
"""

import argparse
import logging
import os

import uvicorn
from shared import otel_filter  # noqa: F401 - suppress noisy dequeue_event spans

from a2a.server.apps.jsonrpc.starlette_app import A2AStarletteApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCard, AgentCapabilities, AgentSkill
from dotenv import load_dotenv
from starlette.middleware.base import BaseHTTPMiddleware
from opentelemetry import context as otel_context
from opentelemetry.propagate import extract

from .agent_executor import InterviewCommunicationExecutor

# Load environment variables
load_dotenv(override=True)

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
        if "traceparent" in carrier:
            logger.debug(
                f"[Trace] Extracted traceparent: {carrier['traceparent'][:50]}..."
            )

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


def main():
    """Start the Interview Communication A2A Server"""

    parser = argparse.ArgumentParser(description="Interview Communication A2A Server")
    parser.add_argument("--host", type=str, default=os.environ.get("A2A_HOST", "0.0.0.0"), help="Host to bind to")
    parser.add_argument("--port", type=int, default=int(os.environ.get("A2A_PORT", "10003")), help="Port to listen on")
    parser.add_argument(
        "--no-update-env", action="store_true", help="Do not update .env file"
    )
    args = parser.parse_args()

    host = args.host
    port = args.port

    # 1. Define Agent capabilities
    capabilities = AgentCapabilities(
        streaming=False,
        push_notifications=False,
    )

    # 2. Define Agent skill
    skill = AgentSkill(
        id="interview_preparation",
        name="Interview Preparation",
        description="Generates comprehensive interview materials, questions, and communication templates",
        tags=["interview", "communication", "email templates"],
        examples=[
            "Prepare interview materials for top candidates",
            "Generate personalized communication templates",
        ],
    )

    # 3. Create Agent Card
    agent_card = AgentCard(
        name="Interview Communication Agent",
        description="Expert in preparing interview materials and candidate communications",
        url=f"http://{host}:{port}/",
        version="1.0.0",
        capabilities=capabilities,
        skills=[skill],
        default_input_modes=["text"],
        default_output_modes=["text"],
    )

    # 4. Create Request Handler
    request_handler = DefaultRequestHandler(
        agent_executor=InterviewCommunicationExecutor(),
        task_store=InMemoryTaskStore(),
    )

    # 5. Build A2A Server Application
    server = A2AStarletteApplication(
        agent_card=agent_card, http_handler=request_handler
    )

    # 6. Add OpenTelemetry middleware for trace context extraction
    app = server.build()
    app.add_middleware(OpenTelemetryMiddleware)

    # 7. Start the server
    logger.info(f"{'='*60}")
    logger.info(f"Starting Interview Communication A2A Server")
    logger.info(f"Host: {host}")
    logger.info(f"Port: {port}")
    logger.info(f"URL: http://{host}:{port}/")
    logger.info(f"Agent Card: http://{host}:{port}/.well-known/agent-card.json")
    logger.info(f"{'='*60}")

    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
