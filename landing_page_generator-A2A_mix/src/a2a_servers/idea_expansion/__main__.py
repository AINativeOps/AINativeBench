"""Layer 1: Server Entry - A2A Server for Idea Expansion"""

import logging

import uvicorn
from a2a.server.apps import A2AStarletteApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCard, AgentCapabilities, AgentSkill
from starlette.middleware.base import BaseHTTPMiddleware
from opentelemetry import context as otel_context
from opentelemetry.propagate import extract

from .agent_executor import IdeaExpansionExecutor


class OpenTelemetryMiddleware(BaseHTTPMiddleware):
    """Middleware to extract and set OpenTelemetry context from HTTP headers."""

    async def dispatch(self, request, call_next):
        # Extract trace context from HTTP headers (W3C Trace Context)
        carrier = dict(request.headers)
        extracted_context = extract(carrier)

        # Log trace propagation for debugging
        logger = logging.getLogger(__name__)
        if "traceparent" in carrier:
            logger.debug(
                f"[Trace] Extracted traceparent: {carrier['traceparent'][:50]}..."
            )

        # Attach the context for this request
        token = otel_context.attach(extracted_context)
        try:
            response = await call_next(request)
            return response
        except Exception as e:
            # Exception still maintains context
            logger.error(f"[Trace] Request failed but context maintained: {e}")
            raise
        finally:
            otel_context.detach(token)
            logger.debug("[Trace] Context detached")


def main():
    """Start the Idea Expansion A2A Server"""

    # Define agent capabilities
    capabilities = AgentCapabilities(
        streaming=False,
        push_notifications=False,
    )

    # Define agent skill
    skill = AgentSkill(
        id="idea_expansion",
        name="Idea Expansion",
        description="Expands and refines user ideas with market research and analysis",
        tags=["idea", "expansion", "analysis", "market-research"],
        examples=[
            "Expand this idea: AI-powered fitness app",
            "Refine my startup concept about sustainable food delivery",
        ],
    )

    # Create Agent Card (agent's business card)
    agent_card = AgentCard(
        name="Idea Expansion Agent",
        description="Expert at expanding and refining ideas with comprehensive market research",
        url="http://localhost:10001/",
        version="1.0.0",
        capabilities=capabilities,
        skills=[skill],
        default_input_modes=["text"],
        default_output_modes=["text"],
    )

    # Create Request Handler
    request_handler = DefaultRequestHandler(
        agent_executor=IdeaExpansionExecutor(),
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
    print("🚀 Starting Idea Expansion A2A Server on http://localhost:10001")
    uvicorn.run(app, host="0.0.0.0", port=10001)


if __name__ == "__main__":
    main()
