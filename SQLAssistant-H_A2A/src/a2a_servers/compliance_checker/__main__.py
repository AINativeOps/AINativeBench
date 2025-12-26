"""
Layer 1: A2A Server Entry Point for Compliance Checker Crew.

This module initializes and starts the A2A HTTP server that wraps
the Compliance Checker Crew, making it accessible via JSONRPC protocol.
"""

import uvicorn
from a2a.server.apps import A2AStarletteApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import AgentCard, AgentCapabilities, AgentSkill
from starlette.middleware.base import BaseHTTPMiddleware
from opentelemetry import context as otel_context
from opentelemetry.propagate import extract

from .agent_executor import ComplianceCheckerExecutor


class OpenTelemetryMiddleware(BaseHTTPMiddleware):
    """Extract and set OpenTelemetry context from HTTP headers."""

    async def dispatch(self, request, call_next):
        carrier = dict(request.headers)
        extracted_context = extract(carrier)
        token = otel_context.attach(extracted_context)
        try:
            response = await call_next(request)
            return response
        finally:
            otel_context.detach(token)


def main():
    """
    Initialize and start the Compliance Checker A2A Server.

    Server runs on http://localhost:10002/
    """

    # 1. Define agent capabilities
    capabilities = AgentCapabilities(
        streaming=False,
        push_notifications=False,
    )

    # 2. Define agent skill
    skill = AgentSkill(
        id="compliance_check",
        name="SQL Compliance Checking",
        description="Ensures SQL queries meet security and compliance standards",
        tags=["compliance", "security", "governance", "pii"],
        examples=[
            "Check if query exposes PII data",
            "Validate query for dangerous operations",
            "Ensure query follows data governance policies",
        ],
    )

    # 3. Create Agent Card
    agent_card = AgentCard(
        name="Compliance Checker Agent",
        description="Data governance officer ensuring SQL queries meet security standards",
        url="http://localhost:10002/",
        version="1.0.0",
        capabilities=capabilities,
        skills=[skill],
        default_input_modes=["text"],
        default_output_modes=["text"],
    )

    # 4. Create request handler
    request_handler = DefaultRequestHandler(
        agent_executor=ComplianceCheckerExecutor(),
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
    print("Compliance Checker A2A Server")
    print("=" * 60)
    print(f"Server URL: {agent_card.url}")
    print(f"Agent Card: {agent_card.url}.well-known/agent-card.json")
    print("=" * 60)

    uvicorn.run(app, host="localhost", port=10002)


if __name__ == "__main__":
    main()
