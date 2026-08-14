"""Memory Tracing Module for CrewAI with Langfuse Integration

This module provides event listeners to trace CrewAI memory operations
(query, save, retrieval) as Langfuse spans with detailed content.
"""

import json
import logging
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

from crewai.utilities.events import crewai_event_bus
from crewai.utilities.events.memory_events import (
    MemoryQueryStartedEvent,
    MemoryQueryCompletedEvent,
    MemoryQueryFailedEvent,
    MemorySaveStartedEvent,
    MemorySaveCompletedEvent,
    MemorySaveFailedEvent,
    MemoryRetrievalStartedEvent,
    MemoryRetrievalCompletedEvent,
)

logger = logging.getLogger(__name__)

# Maximum content length for input/output fields (to avoid excessive data)
MAX_CONTENT_LENGTH = 5000
MAX_RESULTS_TO_SHOW = 10


def _truncate(text: Optional[str], max_length: int = MAX_CONTENT_LENGTH) -> Optional[str]:
    """Truncate text to max length with indicator."""
    if text is None:
        return None
    if len(text) <= max_length:
        return text
    return text[:max_length] + f"... [truncated, total {len(text)} chars]"


def _format_results(results: Any, max_items: int = MAX_RESULTS_TO_SHOW) -> Any:
    """Format query results for display."""
    if results is None:
        return None
    if isinstance(results, list):
        formatted = []
        for i, item in enumerate(results[:max_items]):
            if isinstance(item, dict):
                # Extract key fields from result dict
                formatted.append({
                    "index": i,
                    "content": _truncate(str(item.get("context", item.get("content", item.get("text", str(item))))), 500),
                    "score": item.get("score"),
                    "metadata": item.get("metadata"),
                })
            else:
                formatted.append({"index": i, "content": _truncate(str(item), 500)})
        if len(results) > max_items:
            formatted.append({"note": f"... and {len(results) - max_items} more results"})
        return formatted
    return _truncate(str(results), MAX_CONTENT_LENGTH)


def _safe_serialize(obj: Any) -> Any:
    """Safely serialize object for JSON."""
    try:
        if obj is None:
            return None
        if isinstance(obj, (str, int, float, bool)):
            return obj
        if isinstance(obj, (list, tuple)):
            return [_safe_serialize(item) for item in obj]
        if isinstance(obj, dict):
            return {str(k): _safe_serialize(v) for k, v in obj.items()}
        if hasattr(obj, '__dict__'):
            return _safe_serialize(obj.__dict__)
        return str(obj)
    except Exception:
        return str(obj)


class MemoryTracingListener:
    """Listener that traces CrewAI memory operations to Langfuse.
    
    This class registers handlers for memory events and creates
    corresponding Langfuse spans with detailed input/output for observability.
    """
    
    def __init__(self, langfuse_client: Any):
        """Initialize the memory tracing listener.
        
        Args:
            langfuse_client: Initialized Langfuse client instance
        """
        self.langfuse = langfuse_client
        self._active_spans: Dict[str, Any] = {}
        self._event_data: Dict[str, Dict[str, Any]] = {}  # Store event data for completion
        self._registered = False
        
    def setup_listeners(self) -> None:
        """Register event handlers for memory events."""
        if self._registered:
            logger.debug("[MemoryTracing] Listeners already registered, skipping")
            return
            
        if not self.langfuse:
            logger.warning("[MemoryTracing] No Langfuse client provided, skipping listener setup")
            return
        
        logger.info("[MemoryTracing] Setting up memory event listeners")
        
        # Memory Query Events
        @crewai_event_bus.on(MemoryQueryStartedEvent)
        def on_memory_query_started(source: Any, event: MemoryQueryStartedEvent) -> None:
            try:
                span_key = f"query_{event.timestamp}_{id(event)}"
                
                input_data = {
                    "query": event.query,
                    "limit": event.limit,
                    "score_threshold": event.score_threshold,
                }
                
                span = self.langfuse.start_span(
                    name=f"memory_query/{event.source_type or 'unknown'}",
                    input=input_data,
                    metadata={
                        "memory_type": event.source_type,
                        "operation": "query",
                        "source_fingerprint": event.source_fingerprint,
                        "timestamp": str(event.timestamp),
                    }
                )
                self._active_spans[span_key] = span
                self._event_data[span_key] = {
                    "query": event.query,
                    "limit": event.limit,
                    "start_time": time.time(),
                }
                logger.info(f"[MemoryTracing] Query started: type={event.source_type}, query={event.query[:100] if event.query else 'None'}...")
            except Exception as e:
                logger.warning(f"[MemoryTracing] Failed to trace query start: {e}", exc_info=True)
        
        @crewai_event_bus.on(MemoryQueryCompletedEvent)
        def on_memory_query_completed(source: Any, event: MemoryQueryCompletedEvent) -> None:
            try:
                # Find matching span by looking for query match
                span_key = None
                span = None
                for key, stored_data in list(self._event_data.items()):
                    if key.startswith("query_") and stored_data.get("query") == event.query:
                        span_key = key
                        span = self._active_spans.pop(key, None)
                        self._event_data.pop(key, None)
                        break
                
                results_count = len(event.results) if event.results else 0
                formatted_results = _format_results(event.results)
                
                output_data = {
                    "results_count": results_count,
                    "results": formatted_results,
                    "query_time_ms": event.query_time_ms,
                }
                
                if span:
                    span.update(output=output_data)
                    span.end()
                    logger.info(f"[MemoryTracing] Query completed: type={event.source_type}, results={results_count}, time={event.query_time_ms:.2f}ms")
                else:
                    # Create standalone span with full data
                    standalone = self.langfuse.start_span(
                        name=f"memory_query/{event.source_type or 'unknown'}",
                        input={"query": event.query, "limit": event.limit, "score_threshold": event.score_threshold},
                        output=output_data,
                        metadata={
                            "memory_type": event.source_type,
                            "operation": "query",
                            "note": "standalone_span_no_start_event",
                        }
                    )
                    standalone.end()
                    logger.info(f"[MemoryTracing] Query completed (standalone): type={event.source_type}, results={results_count}")
            except Exception as e:
                logger.warning(f"[MemoryTracing] Failed to trace query completion: {e}", exc_info=True)
        
        @crewai_event_bus.on(MemoryQueryFailedEvent)
        def on_memory_query_failed(source: Any, event: MemoryQueryFailedEvent) -> None:
            try:
                span_key = None
                span = None
                for key, stored_data in list(self._event_data.items()):
                    if key.startswith("query_") and stored_data.get("query") == event.query:
                        span_key = key
                        span = self._active_spans.pop(key, None)
                        self._event_data.pop(key, None)
                        break
                
                error_output = {
                    "error": event.error,
                    "status": "failed",
                }
                
                if span:
                    span.update(output=error_output, level="ERROR", status_message=event.error)
                    span.end()
                else:
                    standalone = self.langfuse.start_span(
                        name=f"memory_query/{event.source_type or 'unknown'}",
                        input={"query": event.query, "limit": event.limit},
                        output=error_output,
                        level="ERROR",
                        status_message=event.error,
                        metadata={"memory_type": event.source_type, "operation": "query"},
                    )
                    standalone.end()
                logger.warning(f"[MemoryTracing] Query failed: type={event.source_type}, error={event.error}")
            except Exception as e:
                logger.warning(f"[MemoryTracing] Failed to trace query failure: {e}", exc_info=True)
        
        # Memory Save Events
        @crewai_event_bus.on(MemorySaveStartedEvent)
        def on_memory_save_started(source: Any, event: MemorySaveStartedEvent) -> None:
            try:
                span_key = f"save_{event.timestamp}_{id(event)}"
                
                input_data = {
                    "value": _truncate(event.value),
                    "agent_role": event.agent_role,
                    "metadata": _safe_serialize(event.metadata),
                }
                
                span = self.langfuse.start_span(
                    name=f"memory_save/{event.source_type or 'unknown'}",
                    input=input_data,
                    metadata={
                        "memory_type": event.source_type,
                        "operation": "save",
                        "agent_role": event.agent_role,
                        "source_fingerprint": event.source_fingerprint,
                        "value_length": len(event.value) if event.value else 0,
                    }
                )
                self._active_spans[span_key] = span
                self._event_data[span_key] = {
                    "value_hash": hash(event.value) if event.value else None,
                    "agent_role": event.agent_role,
                    "start_time": time.time(),
                }
                logger.info(f"[MemoryTracing] Save started: type={event.source_type}, agent={event.agent_role}, value_len={len(event.value) if event.value else 0}")
            except Exception as e:
                logger.warning(f"[MemoryTracing] Failed to trace save start: {e}", exc_info=True)
        
        @crewai_event_bus.on(MemorySaveCompletedEvent)
        def on_memory_save_completed(source: Any, event: MemorySaveCompletedEvent) -> None:
            try:
                span_key = None
                span = None
                value_hash = hash(event.value) if event.value else None
                for key, stored_data in list(self._event_data.items()):
                    if key.startswith("save_") and stored_data.get("value_hash") == value_hash:
                        span_key = key
                        span = self._active_spans.pop(key, None)
                        self._event_data.pop(key, None)
                        break
                
                output_data = {
                    "status": "success",
                    "save_time_ms": event.save_time_ms,
                    "value_saved_length": len(event.value) if event.value else 0,
                }
                
                if span:
                    span.update(output=output_data)
                    span.end()
                    logger.info(f"[MemoryTracing] Save completed: type={event.source_type}, time={event.save_time_ms:.2f}ms")
                else:
                    standalone = self.langfuse.start_span(
                        name=f"memory_save/{event.source_type or 'unknown'}",
                        input={"value": _truncate(event.value), "agent_role": event.agent_role},
                        output=output_data,
                        metadata={"memory_type": event.source_type, "operation": "save"},
                    )
                    standalone.end()
                    logger.info(f"[MemoryTracing] Save completed (standalone): type={event.source_type}")
            except Exception as e:
                logger.warning(f"[MemoryTracing] Failed to trace save completion: {e}", exc_info=True)
        
        @crewai_event_bus.on(MemorySaveFailedEvent)
        def on_memory_save_failed(source: Any, event: MemorySaveFailedEvent) -> None:
            try:
                span_key = None
                span = None
                value_hash = hash(event.value) if event.value else None
                for key, stored_data in list(self._event_data.items()):
                    if key.startswith("save_") and stored_data.get("value_hash") == value_hash:
                        span_key = key
                        span = self._active_spans.pop(key, None)
                        self._event_data.pop(key, None)
                        break
                
                error_output = {
                    "error": event.error,
                    "status": "failed",
                }
                
                if span:
                    span.update(output=error_output, level="ERROR", status_message=event.error)
                    span.end()
                else:
                    standalone = self.langfuse.start_span(
                        name=f"memory_save/{event.source_type or 'unknown'}",
                        input={"value": _truncate(event.value), "agent_role": event.agent_role},
                        output=error_output,
                        level="ERROR",
                        status_message=event.error,
                        metadata={"memory_type": event.source_type, "operation": "save"},
                    )
                    standalone.end()
                logger.warning(f"[MemoryTracing] Save failed: type={event.source_type}, error={event.error}")
            except Exception as e:
                logger.warning(f"[MemoryTracing] Failed to trace save failure: {e}", exc_info=True)
        
        # Memory Retrieval Events (aggregated retrieval for task prompts)
        @crewai_event_bus.on(MemoryRetrievalStartedEvent)
        def on_memory_retrieval_started(source: Any, event: MemoryRetrievalStartedEvent) -> None:
            try:
                span_key = f"retrieval_{event.task_id or event.timestamp}_{id(event)}"
                
                input_data = {
                    "task_id": event.task_id,
                }
                
                span = self.langfuse.start_span(
                    name=f"memory_retrieval/{event.source_type or 'task'}",
                    input=input_data,
                    metadata={
                        "memory_type": event.source_type,
                        "operation": "retrieval",
                        "task_id": event.task_id,
                    }
                )
                self._active_spans[span_key] = span
                self._event_data[span_key] = {
                    "task_id": event.task_id,
                    "start_time": time.time(),
                }
                logger.info(f"[MemoryTracing] Retrieval started: task_id={event.task_id}")
            except Exception as e:
                logger.warning(f"[MemoryTracing] Failed to trace retrieval start: {e}", exc_info=True)
        
        @crewai_event_bus.on(MemoryRetrievalCompletedEvent)
        def on_memory_retrieval_completed(source: Any, event: MemoryRetrievalCompletedEvent) -> None:
            try:
                span_key = None
                span = None
                for key, stored_data in list(self._event_data.items()):
                    if key.startswith("retrieval_") and stored_data.get("task_id") == event.task_id:
                        span_key = key
                        span = self._active_spans.pop(key, None)
                        self._event_data.pop(key, None)
                        break
                
                memory_content_length = len(event.memory_content) if event.memory_content else 0
                
                output_data = {
                    "memory_content": _truncate(event.memory_content),
                    "memory_content_length": memory_content_length,
                    "retrieval_time_ms": event.retrieval_time_ms,
                }
                
                if span:
                    span.update(output=output_data)
                    span.end()
                    logger.info(f"[MemoryTracing] Retrieval completed: task_id={event.task_id}, content_len={memory_content_length}, time={event.retrieval_time_ms:.2f}ms")
                else:
                    standalone = self.langfuse.start_span(
                        name=f"memory_retrieval/{event.source_type or 'task'}",
                        input={"task_id": event.task_id},
                        output=output_data,
                        metadata={"memory_type": event.source_type, "operation": "retrieval"},
                    )
                    standalone.end()
                    logger.info(f"[MemoryTracing] Retrieval completed (standalone): task_id={event.task_id}")
            except Exception as e:
                logger.warning(f"[MemoryTracing] Failed to trace retrieval completion: {e}", exc_info=True)
        
        self._registered = True
        logger.info("[MemoryTracing] Memory event listeners registered successfully")
    
    def cleanup(self) -> None:
        """Clean up any remaining active spans."""
        for span_key, span in list(self._active_spans.items()):
            try:
                span.end(metadata={"event_type": "cleanup", "reason": "listener_shutdown"})
            except Exception:
                pass
        self._active_spans.clear()
        self._event_data.clear()


# Global instance holder
_memory_tracing_listener: Optional[MemoryTracingListener] = None


def setup_memory_tracing(langfuse_client: Any) -> Optional[MemoryTracingListener]:
    """Set up memory tracing with the given Langfuse client.
    
    Args:
        langfuse_client: Initialized Langfuse client
        
    Returns:
        MemoryTracingListener instance or None if setup failed
    """
    global _memory_tracing_listener
    
    if _memory_tracing_listener is not None:
        logger.debug("[MemoryTracing] Memory tracing already set up")
        return _memory_tracing_listener
    
    if langfuse_client is None:
        logger.warning("[MemoryTracing] No Langfuse client provided, memory tracing disabled")
        return None
    
    try:
        _memory_tracing_listener = MemoryTracingListener(langfuse_client)
        _memory_tracing_listener.setup_listeners()
        return _memory_tracing_listener
    except Exception as e:
        logger.error(f"[MemoryTracing] Failed to set up memory tracing: {e}")
        return None


def get_memory_tracing_listener() -> Optional[MemoryTracingListener]:
    """Get the current memory tracing listener instance."""
    return _memory_tracing_listener
