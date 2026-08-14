"""
Layer 1: A2A Server Entry Point for SQL Generation Crew.

This module initializes and starts the A2A HTTP server that wraps
the SQL Generation Crew, making it accessible via JSONRPC protocol.
"""

import argparse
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

from .agent_executor import SQLGenerationExecutor
from contextvars import ContextVar
_UPSTREAM_PARENT_OBS_ID: ContextVar = ContextVar("langfuse_upstream_parent_obs_id", default=None)
def _set_upstream_parent_obs_id(val): return _UPSTREAM_PARENT_OBS_ID.set(val)
def _reset_upstream_parent_obs_id(tok): _UPSTREAM_PARENT_OBS_ID.reset(tok)


def get_server_config():
    """Get server host and port from environment variables or defaults."""
    return (
        os.environ.get("A2A_HOST", "0.0.0.0"),
        int(os.environ.get("A2A_PORT", "11001"))
    )


class OpenTelemetryMiddleware(BaseHTTPMiddleware):
    """Extract and set OpenTelemetry context from HTTP headers."""

    async def dispatch(self, request, call_next):
        # Extract trace context from HTTP headers (W3C Trace Context)
        carrier = dict(request.headers)
        extracted_context = extract(carrier)
        parent_observation_id = request.headers.get(
            "x-langfuse-parent-observation-id"
        )

        # Attach the extracted context to the current request
        token = otel_context.attach(extracted_context)
        parent_token = _set_upstream_parent_obs_id(parent_observation_id)

        try:
            # Process the request with the trace context
            response = await call_next(request)
            return response
        finally:
            # Detach context to avoid memory leaks
            _UPSTREAM_PARENT_OBS_ID.set(None)
            otel_context.detach(token)


def main():
    """
    Initialize and start the SQL Generation A2A Server.

    Server runs on http://0.0.0.0:11001/ (configurable via --port, --host, or A2A_HOST/A2A_PORT)
    """
    parser = argparse.ArgumentParser(description="SQL Generation A2A Server")
    parser.add_argument("--host", type=str, default=None, help="Host to bind to")
    parser.add_argument("--port", type=int, default=None, help="Port to listen on")
    args = parser.parse_args()

    host, port = get_server_config()
    if args.host:
        host = args.host
    if args.port:
        port = args.port

    # 1. Define agent capabilities
    capabilities = AgentCapabilities(
        streaming=False,
        push_notifications=False,
    )

    # 2. Define agent skill
    skill = AgentSkill(
        id="sql_generation",
        name="SQL Generation and Review",
        description="Converts natural language queries into validated SQL queries",
        tags=["sql", "generation", "review", "database"],
        examples=[
            "Show me all customers from New York",
            "What are the top 5 products by sales?",
            "Find employees hired in 2023",
        ],
    )

    # 3. Create Agent Card (agent's business card)
    agent_card = AgentCard(
        name="SQL Generation Agent",
        description="Expert SQL generation and review agent that converts natural language to SQL",
        url=f"http://{host}:{port}/",
        version="1.0.0",
        capabilities=capabilities,
        skills=[skill],
        default_input_modes=["text"],
        default_output_modes=["text"],
    )

    # 4. Create request handler
    request_handler = DefaultRequestHandler(
        agent_executor=SQLGenerationExecutor(),
        task_store=InMemoryTaskStore(),
    )

    # 5. Build A2A server application
    server = A2AStarletteApplication(
        agent_card=agent_card, http_handler=request_handler
    )

    app = server.build()

    # 6. Add OpenTelemetry middleware for trace context propagation
    app.add_middleware(OpenTelemetryMiddleware)

    # 7. Start the server
    print("=" * 60)
    print("SQL Generation A2A Server")
    print("=" * 60)
    print(f"Server URL: {agent_card.url}")
    print(f"Agent Card: {agent_card.url}.well-known/agent-card.json")
    print("=" * 60)

    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
