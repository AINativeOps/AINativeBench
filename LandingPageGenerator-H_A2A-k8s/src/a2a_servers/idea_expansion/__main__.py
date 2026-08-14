"""Layer 1: Server Entry - A2A Server for Idea Expansion"""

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

from .agent_executor import IdeaExpansionExecutor


class OpenTelemetryMiddleware(BaseHTTPMiddleware):
    """Middleware to extract and set OpenTelemetry context from HTTP headers."""

    async def dispatch(self, request, call_next):
        # Extract trace context from HTTP headers (W3C Trace Context)
        carrier = dict(request.headers)
        extracted_context = extract(carrier)
        parent_obs_id = request.headers.get("x-langfuse-parent-observation-id")

        # Log trace propagation for debugging
        logger = logging.getLogger(__name__)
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
    """Start the Idea Expansion A2A Server"""

    host = os.environ.get("A2A_HOST", "0.0.0.0")
    port = int(os.environ.get("A2A_PORT", "10001"))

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
        url=f"http://{host}:{port}/",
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
    print(f"🚀 Starting Idea Expansion A2A Server on http://{host}:{port}")
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
