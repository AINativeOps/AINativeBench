"""Helpers for Langfuse v4 integrations."""

from __future__ import annotations

import os
from contextvars import ContextVar
from contextlib import nullcontext
from typing import Any

LANGFUSE_PARENT_OBSERVATION_HEADER = "x-langfuse-parent-observation-id"
_UPSTREAM_PARENT_OBSERVATION_ID: ContextVar[str | None] = ContextVar(
    "langfuse_upstream_parent_observation_id",
    default=None,
)


def _get_langfuse_base_url() -> str:
    return os.environ.get("LANGFUSE_BASE_URL", "http://localhost:3000")


def init_langfuse_client():
    """Initialize a Langfuse v4 client."""
    from langfuse import Langfuse

    return Langfuse(
        secret_key=os.environ.get("LANGFUSE_SECRET_KEY"),
        public_key=os.environ.get("LANGFUSE_PUBLIC_KEY"),
        base_url=_get_langfuse_base_url(),
    )


def start_langfuse_span(langfuse_client, name: str, trace_context: dict | None = None):
    """Create a span context manager using Langfuse v4 observations."""
    if not langfuse_client:
        return nullcontext()

    kwargs: dict[str, Any] = {"as_type": "span", "name": name}
    if trace_context:
        kwargs["trace_context"] = trace_context
    return langfuse_client.start_as_current_observation(**kwargs)


def get_current_trace_id(observation: Any) -> str | None:
    """Best-effort access to the current trace id across SDK versions."""
    return getattr(observation, "trace_id", None)


def get_current_observation_id(langfuse_client) -> str | None:
    """Return the current Langfuse observation id when available."""
    if not langfuse_client or not hasattr(langfuse_client, "get_current_observation_id"):
        return None
    try:
        return langfuse_client.get_current_observation_id()
    except Exception:
        return None


def set_upstream_parent_observation_id(observation_id: str | None):
    """Store the upstream Langfuse observation id for the current request context."""
    return _UPSTREAM_PARENT_OBSERVATION_ID.set(observation_id)


def reset_upstream_parent_observation_id(token) -> None:
    """Reset the stored upstream Langfuse observation id."""
    _UPSTREAM_PARENT_OBSERVATION_ID.reset(token)


def get_current_otel_trace_context() -> dict[str, str] | None:
    """Extract the current OpenTelemetry trace and parent span ids for Langfuse."""
    try:
        from opentelemetry import trace

        span = trace.get_current_span()
        span_context = span.get_span_context()
        if not span_context or not span_context.is_valid:
            return None

        trace_id = format(span_context.trace_id, "032x")
        parent_span_id = _UPSTREAM_PARENT_OBSERVATION_ID.get() or format(
            span_context.span_id, "016x"
        )
        return {
            "trace_id": trace_id,
            "parent_span_id": parent_span_id,
        }
    except Exception:
        return None


def init_openlit_for_langfuse(
    langfuse_client,
    disable_batch: bool = True,
    disabled_instrumentors: list[str] | None = None,
) -> None:
    """Initialize OpenLit with a Langfuse-compatible tracer when possible."""
    import openlit
    import inspect

    kwargs: dict[str, Any] = {"disable_batch": disable_batch}
    if disabled_instrumentors:
        kwargs["disabled_instrumentors"] = disabled_instrumentors

    tracer = getattr(langfuse_client, "_otel_tracer", None)
    init_signature = inspect.signature(openlit.init)
    if tracer is not None and "tracer" in init_signature.parameters:
        kwargs["tracer"] = tracer

    openlit.init(**kwargs)


def get_trace_by_id(langfuse_client, trace_id: str):
    """Retrieve a trace using the Langfuse v4 API."""
    api = getattr(langfuse_client, "api", None)
    if api is None:
        return None

    return api.trace.get(trace_id)
