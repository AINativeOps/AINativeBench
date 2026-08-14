"""Book Reviewer A2A Server - Layer 1: Server Entry Point"""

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
from a2a.types import AgentCapabilities, AgentCard, AgentSkill
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))
from a2a_servers.book_reviewer.agent import BookReviewerAgent
from a2a_servers.book_reviewer.agent_executor import BookReviewerExecutor
from shared.server_config import find_free_port, update_env_file, construct_server_url, is_port_available

load_dotenv()
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class OpenTelemetryMiddleware(BaseHTTPMiddleware):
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


@click.command()
@click.option('--host', default=os.environ.get("A2A_HOST", "0.0.0.0"))
@click.option('--port', default=None, type=int)
@click.option('--no-update-env', is_flag=True)
def main(host: str, port: int, no_update_env: bool):
    """Start the Book Reviewer A2A agent server."""
    if not os.getenv('OPENAI_API_KEY'):
        logger.error("OPENAI_API_KEY not set")
        sys.exit(1)
    
    if port is None:
        port = int(os.environ.get("A2A_PORT", "0"))
        if port > 0 and is_port_available(port):
            logger.info(f"✅ Using A2A_PORT={port}")
        else:
            port = 0
    if port == 0:
        port = None
    if port is None:
        default_port = 10003
        if is_port_available(default_port):
            port = default_port
        else:
            port = find_free_port(start_port=default_port + 1, max_attempts=100, step=1)
        logger.info(f"✅ Using port: {port}")
    
    capabilities = AgentCapabilities(streaming=False, push_notifications=False)
    skill = AgentSkill(
        id='book_review',
        name='Book Review',
        description='Reviews complete books for quality, consistency, and coherence across all chapters.',
        tags=['book-writing', 'review', 'quality-assurance', 'editing'],
        examples=['Review a book about AI trends', 'Check consistency of a Python guide']
    )
    
    agent_host_url = construct_server_url(host, port, os.getenv('HOST_OVERRIDE'))
    if not agent_host_url.endswith('/'):
        agent_host_url += '/'
    
    if not no_update_env:
        try:
            update_env_file('BOOK_REVIEWER_URL', f'http://{host}:{port}')
        except Exception as e:
            logger.warning(f"⚠️  Could not update .env: {e}")
    
    agent_card = AgentCard(
        name='Book Reviewer',
        description='Expert book review agent that evaluates complete books for quality and consistency.',
        url=agent_host_url,
        version='1.0.0',
        default_input_modes=BookReviewerAgent.SUPPORTED_CONTENT_TYPES,
        default_output_modes=BookReviewerAgent.SUPPORTED_CONTENT_TYPES,
        capabilities=capabilities,
        skills=[skill]
    )
    
    request_handler = DefaultRequestHandler(
        agent_executor=BookReviewerExecutor(),
        task_store=InMemoryTaskStore()
    )
    
    server = A2AStarletteApplication(agent_card=agent_card, http_handler=request_handler)
    app = server.build()
    app.add_middleware(OpenTelemetryMiddleware)
    
    logger.info(f"{'='*60}")
    logger.info(f"Starting {agent_card.name} v{agent_card.version}")
    logger.info(f"Server URL: {agent_host_url}")
    logger.info(f"Listening on {host}:{port}")
    logger.info(f"{'='*60}")
    
    uvicorn.run(app, host=host, port=port)


if __name__ == '__main__':
    main()
