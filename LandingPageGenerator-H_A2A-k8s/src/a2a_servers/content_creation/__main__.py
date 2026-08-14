"""Layer 1: Server Entry - A2A Server for Content Creation"""

import logging
import os

import uvicorn
from shared import otel_filter  # noqa: F401 - suppress noisy dequeue_event spans

from a2a.server.apps.jsonrpc.starlette_app import A2AStarletteApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCard, AgentCapabilities, AgentSkill
from starlette.middleware.base import BaseHTTPMiddleware
from opentelemetry import context as otel_context
from opentelemetry.propagate import extract

from .agent_executor import ContentCreationExecutor


class OpenTelemetryMiddleware(BaseHTTPMiddleware):
    """Middleware to extract and set OpenTelemetry context from HTTP headers."""

    async def dispatch(self, request, call_next):
        carrier = dict(request.headers)
        extracted_context = extract(carrier)

        logger = logging.getLogger(__name__)
        if "traceparent" in carrier:
            logger.debug(
                f"[Trace] Extracted traceparent: {carrier['traceparent'][:50]}..."
            )

        token = otel_context.attach(extracted_context)
        try:
            response = await call_next(request)
            return response
        except Exception as e:
            logger.error(f"[Trace] Request failed but context maintained: {e}")
            raise
        finally:
            otel_context.detach(token)
            logger.debug("[Trace] Context detached")


def main():
    """Start the Content Creation A2A Server"""

    host = os.environ.get("A2A_HOST", "0.0.0.0")
    port = int(os.environ.get("A2A_PORT", "10003"))

    # Define agent capabilities
    capabilities = AgentCapabilities(
        streaming=False,
        push_notifications=False,
    )

    # Define agent skill
    skill = AgentSkill(
        id="content_creation",
        name="Content Creation",
        description="Generates complete HTML landing page content from templates",
        tags=["content", "creation", "html", "landing-page", "generation"],
        examples=[
            "Generate landing page for AI startup",
            "Create HTML content for product launch",
        ],
    )

    # Create Agent Card (agent's business card)
    agent_card = AgentCard(
        name="Content Creation Agent",
        description="Expert at generating professional landing page HTML content",
        url=f"http://{host}:{port}/",
        version="1.0.0",
        capabilities=capabilities,
        skills=[skill],
        default_input_modes=["text"],
        default_output_modes=["text"],
    )

    # Create Request Handler
    request_handler = DefaultRequestHandler(
        agent_executor=ContentCreationExecutor(),
        task_store=InMemoryTaskStore(),
    )

    # Build A2A Server
    server = A2AStarletteApplication(
        agent_card=agent_card, http_handler=request_handler
    )

    app = server.build()

    # Add OpenTelemetry middleware for trace context propagation
    app.add_middleware(OpenTelemetryMiddleware)

    # Start server
    print(f"🚀 Starting Content Creation A2A Server on http://{host}:{port}")
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
