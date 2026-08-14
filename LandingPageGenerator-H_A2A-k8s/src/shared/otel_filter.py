"""Suppress A2A SDK internal infrastructure spans from OpenTelemetry traces.

The A2A SDK decorates every class with @trace_class which creates a span
for every method call -- EventQueue polling (0.5s), request handler plumbing,
queue manager operations, etc. These are pure framework noise (0.00-0.01s)
that adds nothing to trace analysis.

This module patches ALL a2a.server classes to remove tracing wrappers by
walking the package and unwrapping every @trace_class-decorated class.
Agent execution, LLM calls, and tool calls from CrewAI/AutoGen/LangGraph
are instrumented separately and unaffected.
"""

import importlib
import inspect
import logging
import pkgutil

logger = logging.getLogger(__name__)


def _unwrap_traced(obj, method_name):
    """Remove trace_function wrapper from a method if present."""
    method = getattr(obj, method_name, None)
    if method is None:
        return
    while hasattr(method, "__wrapped__"):
        method = method.__wrapped__
    setattr(obj, method_name, method)


def _unwrap_class(cls):
    """Remove tracing from ALL public methods on a class decorated with @trace_class."""
    count = 0
    for name, method in inspect.getmembers(cls, inspect.isfunction):
        if name.startswith("__") and name.endswith("__"):
            continue
        if hasattr(method, "__wrapped__"):
            _unwrap_traced(cls, name)
            count += 1
    return count


def apply():
    """Walk a2a.server package and unwrap all @trace_class-decorated classes."""
    try:
        import a2a.server
    except ImportError:
        return

    total = 0
    for _, module_name, _ in pkgutil.walk_packages(
        a2a.server.__path__, prefix="a2a.server."
    ):
        try:
            module = importlib.import_module(module_name)
        except Exception:
            continue

        for _, obj in inspect.getmembers(module, inspect.isclass):
            if obj.__module__ != module_name:
                continue
            count = _unwrap_class(obj)
            if count > 0:
                logger.debug(f"Unwrapped {count} methods on {obj.__name__}")
                total += count

    if total > 0:
        logger.debug(f"otel_filter: unwrapped {total} A2A internal traced methods")


# Apply immediately on import
apply()
