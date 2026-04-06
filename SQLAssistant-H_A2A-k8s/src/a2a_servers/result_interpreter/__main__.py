"""
Layer 1: A2A Server Entry Point for Result Interpreter Crew.

This module initializes and starts the A2A HTTP server that wraps
the Result Interpreter Crew, making it accessible via JSONRPC protocol.
"""

import os
import uvicorn
from a2a.server.apps import A2AStarletteApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCard, AgentCapabilities, AgentSkill
from starlette.middleware.base import BaseHTTPMiddleware
from opentelemetry import context as otel_context
from opentelemetry.propagate import extract

from .agent_executor import ResultInterpreterExecutor
from shared.langfuse_compat import (
    LANGFUSE_PARENT_OBSERVATION_HEADER,
    reset_upstream_parent_observation_id,
    set_upstream_parent_observation_id,
)


def get_server_config():
    """Get server host and port from environment variables or defaults."""
    return (
        os.environ.get("A2A_HOST", "0.0.0.0"),
        int(os.environ.get("A2A_PORT", "11003"))
    )


class OpenTelemetryMiddleware(BaseHTTPMiddleware):
    """Extract and set OpenTelemetry context from HTTP headers."""

    async def dispatch(self, request, call_next):
        carrier = dict(request.headers)
        extracted_context = extract(carrier)
        parent_observation_id = request.headers.get(
            LANGFUSE_PARENT_OBSERVATION_HEADER
        )
        token = otel_context.attach(extracted_context)
        parent_token = set_upstream_parent_observation_id(parent_observation_id)
        try:
            response = await call_next(request)
            return response
        finally:
            reset_upstream_parent_observation_id(parent_token)
            otel_context.detach(token)


def main():
    """
    Initialize and start the Result Interpreter A2A Server.

    Server runs on http://0.0.0.0:11003/ (configurable via A2A_HOST and A2A_PORT)
    """
    host, port = get_server_config()

    # 1. Define agent capabilities
    capabilities = AgentCapabilities(
        streaming=False,
        push_notifications=False,
    )

    # 2. Define agent skill
    skill = AgentSkill(
        id="result_interpretation",
        name="Query Result Interpretation",
        description="Translates technical query results into business-friendly insights",
        tags=["interpretation", "insights", "business", "recommendations"],
        examples=[
            "Interpret sales query results for executives",
            "Explain customer data patterns in simple terms",
            "Provide actionable insights from analytics results",
        ],
    )

    # 3. Create Agent Card
    agent_card = AgentCard(
        name="Result Interpreter Agent",
        description="Business analyst translating query results into insights and recommendations",
        url=f"http://{host}:{port}/",
        version="1.0.0",
        capabilities=capabilities,
        skills=[skill],
        default_input_modes=["text"],
        default_output_modes=["text"],
    )

    # 4. Create request handler
    request_handler = DefaultRequestHandler(
        agent_executor=ResultInterpreterExecutor(),
        task_store=InMemoryTaskStore(),
    )

    # 5. Build A2A server application
    server = A2AStarletteApplication(
        agent_card=agent_card, http_handler=request_handler
    )

    app = server.build()

    # 6. Add OpenTelemetry middleware
    app.add_middleware(OpenTelemetryMiddleware)

    # 7. Start the server
    print("=" * 60)
    print("Result Interpreter A2A Server")
    print("=" * 60)
    print(f"Server URL: {agent_card.url}")
    print(f"Agent Card: {agent_card.url}.well-known/agent-card.json")
    print("=" * 60)

    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    main()
