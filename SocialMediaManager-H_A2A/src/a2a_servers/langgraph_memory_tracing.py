"""LangGraph Memory Tracing Module with Langfuse Integration

This module provides wrappers for LangGraph memory operations (store and checkpointer)
to trace memory operations (read, write, search) as Langfuse spans.
"""

import logging
import time
import os
from typing import Any, Optional, Sequence, Iterable

from langfuse import Langfuse
from langgraph.store.base import BaseStore, Item

logger = logging.getLogger(__name__)

# Maximum content length for input/output fields (to avoid excessive data)
MAX_CONTENT_LENGTH = 3000
MAX_RESULTS_TO_SHOW = 10


def _truncate(text: Optional[str], max_length: int = MAX_CONTENT_LENGTH) -> Optional[str]:
    """Truncate text to max length with indicator."""
    if text is None:
        return None
    if len(text) <= max_length:
        return text
    return text[:max_length] + f"... [truncated, total {len(text)} chars]"


def _safe_serialize(obj: Any) -> Any:
    """Safely serialize object for JSON."""
    try:
        if obj is None:
            return None
        if isinstance(obj, (str, int, float, bool)):
            return obj
        if isinstance(obj, (list, tuple)):
            return [_safe_serialize(item) for item in obj[:MAX_RESULTS_TO_SHOW]]
        if isinstance(obj, dict):
            return {str(k): _safe_serialize(v) for k, v in obj.items()}
        if hasattr(obj, 'model_dump'):
            return _safe_serialize(obj.model_dump())
        if hasattr(obj, '__dict__'):
            return _safe_serialize(obj.__dict__)
        return str(obj)
    except Exception:
        return str(obj)


def _format_store_item(item: Any) -> dict:
    """Format a store Item for tracing output."""
    if item is None:
        return {"item": None}
    
    try:
        if isinstance(item, Item):
            return {
                "key": item.key if hasattr(item, 'key') else None,
                "namespace": list(item.namespace) if hasattr(item, 'namespace') else None,
                "value": _safe_serialize(item.value) if hasattr(item, 'value') else None,
                "created_at": str(item.created_at) if hasattr(item, 'created_at') else None,
                "updated_at": str(item.updated_at) if hasattr(item, 'updated_at') else None,
            }
        else:
            return {"item": _safe_serialize(item)}
    except Exception as e:
        return {"item": str(item)[:500], "format_error": str(e)}


def _format_search_results(results: Any) -> dict:
    """Format search results for tracing output."""
    if results is None:
        return {"results": None, "count": 0}
    
    try:
        if isinstance(results, (list, tuple)):
            formatted = []
            for i, item in enumerate(results[:MAX_RESULTS_TO_SHOW]):
                formatted.append({
                    "index": i,
                    **_format_store_item(item)
                })
            return {
                "results": formatted,
                "count": len(results),
                "shown": len(formatted),
            }
        else:
            return {"results": _safe_serialize(results), "count": 1}
    except Exception as e:
        return {"results": str(results)[:500], "format_error": str(e), "count": 0}


# Global Langfuse client for LangGraph memory tracing
_langfuse_client: Optional[Langfuse] = None


def get_langfuse_client() -> Optional[Langfuse]:
    """Get or create the Langfuse client for memory tracing.
    
    Returns:
        Langfuse client instance or None if initialization fails
    """
    global _langfuse_client
    
    if _langfuse_client is None:
        try:
            _langfuse_client = Langfuse(
                secret_key=os.environ.get("LANGFUSE_SECRET_KEY"),
                public_key=os.environ.get("LANGFUSE_PUBLIC_KEY"),
                host=os.environ.get("LANGFUSE_HOST", "http://localhost:3000"),
            )
            logger.info("[Langfuse] LangGraph memory tracing client initialized")
        except Exception as e:
            logger.warning(f"[Langfuse] Failed to initialize for memory tracing: {e}")
            _langfuse_client = None
    
    return _langfuse_client


class TracedStore(BaseStore):
    """Wrapper class that adds Langfuse tracing to LangGraph BaseStore.
    
    This class wraps an existing store instance (e.g., SqliteStore) and
    traces all memory operations to Langfuse for observability.
    
    Usage:
        from langgraph.store.sqlite import SqliteStore
        
        base_store = SqliteStore(...)
        traced_store = TracedStore(base_store, agent_name="book_reviewer")
        
        # Use traced_store in LangGraph compile
        graph.compile(store=traced_store)
    """
    
    def __init__(
        self,
        base_store: BaseStore,
        agent_name: str = "unknown",
        store_type: str = "langgraph_store",
    ):
        """Initialize the traced store wrapper.
        
        Args:
            base_store: The underlying BaseStore instance to wrap
            agent_name: Name of the agent using this store (for tracing context)
            store_type: Type identifier for the store (e.g., "sqlite", "memory")
        """
        self._base_store = base_store
        self._langfuse = get_langfuse_client()
        self._agent_name = agent_name
        self._store_type = store_type
        
        logger.info(f"[MemoryTracing] TracedStore initialized for agent '{agent_name}' with {store_type}")
    
    def get(
        self,
        namespace: tuple[str, ...],
        key: str,
    ) -> Optional[Item]:
        """Get an item from the store with Langfuse tracing.
        
        Args:
            namespace: The namespace tuple
            key: The item key
            
        Returns:
            The Item if found, None otherwise
        """
        start_time = time.time()
        span = None
        
        try:
            if self._langfuse:
                input_data = {
                    "operation": "get",
                    "namespace": list(namespace),
                    "key": key,
                    "agent": self._agent_name,
                    "store_type": self._store_type,
                }
                
                span = self._langfuse.start_span(
                    name=f"langgraph_store_get/{self._store_type}",
                    input=input_data,
                    metadata={
                        "store_type": self._store_type,
                        "operation": "get",
                        "agent_name": self._agent_name,
                        "namespace": "/".join(namespace),
                    }
                )
            
            result = self._base_store.get(namespace, key)
            
            elapsed_ms = (time.time() - start_time) * 1000
            
            if span:
                output_data = {
                    "status": "success",
                    "found": result is not None,
                    "item": _format_store_item(result) if result else None,
                    "get_time_ms": round(elapsed_ms, 2),
                }
                span.update(output=output_data)
                span.end()
            
            logger.info(f"[MemoryTracing] Store.get completed: agent={self._agent_name}, found={result is not None}, time={elapsed_ms:.2f}ms")
            return result
            
        except Exception as e:
            elapsed_ms = (time.time() - start_time) * 1000
            
            if span:
                span.update(
                    output={"error": str(e), "status": "failed", "get_time_ms": round(elapsed_ms, 2)},
                    level="ERROR",
                    status_message=str(e),
                )
                span.end()
            
            logger.error(f"[MemoryTracing] Store.get failed: agent={self._agent_name}, error={e}")
            raise
    
    def put(
        self,
        namespace: tuple[str, ...],
        key: str,
        value: dict[str, Any],
        index: Optional[Sequence[str]] = None,
    ) -> None:
        """Put an item into the store with Langfuse tracing.
        
        Args:
            namespace: The namespace tuple
            key: The item key
            value: The value dictionary to store
            index: Optional list of fields to index for search
        """
        start_time = time.time()
        span = None
        
        try:
            if self._langfuse:
                input_data = {
                    "operation": "put",
                    "namespace": list(namespace),
                    "key": key,
                    "value_preview": _truncate(str(value), 1000),
                    "value_keys": list(value.keys()) if isinstance(value, dict) else None,
                    "index_fields": list(index) if index else None,
                    "agent": self._agent_name,
                    "store_type": self._store_type,
                }
                
                span = self._langfuse.start_span(
                    name=f"langgraph_store_put/{self._store_type}",
                    input=input_data,
                    metadata={
                        "store_type": self._store_type,
                        "operation": "put",
                        "agent_name": self._agent_name,
                        "namespace": "/".join(namespace),
                        "key": key,
                    }
                )
            
            self._base_store.put(namespace, key, value, index)
            
            elapsed_ms = (time.time() - start_time) * 1000
            
            if span:
                span.update(output={
                    "status": "success",
                    "put_time_ms": round(elapsed_ms, 2),
                })
                span.end()
            
            logger.info(f"[MemoryTracing] Store.put completed: agent={self._agent_name}, key={key}, time={elapsed_ms:.2f}ms")
            
        except Exception as e:
            elapsed_ms = (time.time() - start_time) * 1000
            
            if span:
                span.update(
                    output={"error": str(e), "status": "failed", "put_time_ms": round(elapsed_ms, 2)},
                    level="ERROR",
                    status_message=str(e),
                )
                span.end()
            
            logger.error(f"[MemoryTracing] Store.put failed: agent={self._agent_name}, error={e}")
            raise
    
    def delete(
        self,
        namespace: tuple[str, ...],
        key: str,
    ) -> None:
        """Delete an item from the store with Langfuse tracing.
        
        Args:
            namespace: The namespace tuple
            key: The item key to delete
        """
        start_time = time.time()
        span = None
        
        try:
            if self._langfuse:
                input_data = {
                    "operation": "delete",
                    "namespace": list(namespace),
                    "key": key,
                    "agent": self._agent_name,
                    "store_type": self._store_type,
                }
                
                span = self._langfuse.start_span(
                    name=f"langgraph_store_delete/{self._store_type}",
                    input=input_data,
                    metadata={
                        "store_type": self._store_type,
                        "operation": "delete",
                        "agent_name": self._agent_name,
                        "namespace": "/".join(namespace),
                    }
                )
            
            self._base_store.delete(namespace, key)
            
            elapsed_ms = (time.time() - start_time) * 1000
            
            if span:
                span.update(output={
                    "status": "success",
                    "delete_time_ms": round(elapsed_ms, 2),
                })
                span.end()
            
            logger.info(f"[MemoryTracing] Store.delete completed: agent={self._agent_name}, key={key}, time={elapsed_ms:.2f}ms")
            
        except Exception as e:
            elapsed_ms = (time.time() - start_time) * 1000
            
            if span:
                span.update(
                    output={"error": str(e), "status": "failed", "delete_time_ms": round(elapsed_ms, 2)},
                    level="ERROR",
                    status_message=str(e),
                )
                span.end()
            
            logger.error(f"[MemoryTracing] Store.delete failed: agent={self._agent_name}, error={e}")
            raise
    
    def search(
        self,
        namespace: tuple[str, ...],
        *,
        query: Optional[str] = None,
        filter: Optional[dict[str, Any]] = None,
        limit: int = 10,
        offset: int = 0,
    ) -> list[Item]:
        """Search the store with Langfuse tracing.
        
        Args:
            namespace: The namespace tuple to search in
            query: Optional semantic search query
            filter: Optional filter dictionary
            limit: Maximum number of results
            offset: Offset for pagination
            
        Returns:
            List of matching Items
        """
        start_time = time.time()
        span = None
        
        try:
            if self._langfuse:
                input_data = {
                    "operation": "search",
                    "namespace": list(namespace),
                    "query": query,
                    "filter": _safe_serialize(filter),
                    "limit": limit,
                    "offset": offset,
                    "agent": self._agent_name,
                    "store_type": self._store_type,
                }
                
                span = self._langfuse.start_span(
                    name=f"langgraph_store_search/{self._store_type}",
                    input=input_data,
                    metadata={
                        "store_type": self._store_type,
                        "operation": "search",
                        "agent_name": self._agent_name,
                        "namespace": "/".join(namespace),
                        "has_query": query is not None,
                    }
                )
            
            results = self._base_store.search(namespace, query=query, filter=filter, limit=limit, offset=offset)
            
            elapsed_ms = (time.time() - start_time) * 1000
            
            if span:
                output_data = _format_search_results(results)
                output_data["status"] = "success"
                output_data["search_time_ms"] = round(elapsed_ms, 2)
                span.update(output=output_data)
                span.end()
            
            logger.info(f"[MemoryTracing] Store.search completed: agent={self._agent_name}, results={len(results)}, time={elapsed_ms:.2f}ms")
            return results
            
        except Exception as e:
            elapsed_ms = (time.time() - start_time) * 1000
            
            if span:
                span.update(
                    output={"error": str(e), "status": "failed", "search_time_ms": round(elapsed_ms, 2)},
                    level="ERROR",
                    status_message=str(e),
                )
                span.end()
            
            logger.error(f"[MemoryTracing] Store.search failed: agent={self._agent_name}, error={e}")
            raise
    
    def list_namespaces(
        self,
        *,
        prefix: Optional[tuple[str, ...]] = None,
        suffix: Optional[tuple[str, ...]] = None,
        max_depth: Optional[int] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[tuple[str, ...]]:
        """List namespaces with Langfuse tracing.
        
        Args:
            prefix: Optional prefix to filter namespaces
            suffix: Optional suffix to filter namespaces
            max_depth: Optional maximum depth
            limit: Maximum number of results
            offset: Offset for pagination
            
        Returns:
            List of namespace tuples
        """
        start_time = time.time()
        span = None
        
        try:
            if self._langfuse:
                input_data = {
                    "operation": "list_namespaces",
                    "prefix": list(prefix) if prefix else None,
                    "suffix": list(suffix) if suffix else None,
                    "max_depth": max_depth,
                    "limit": limit,
                    "offset": offset,
                    "agent": self._agent_name,
                    "store_type": self._store_type,
                }
                
                span = self._langfuse.start_span(
                    name=f"langgraph_store_list_namespaces/{self._store_type}",
                    input=input_data,
                    metadata={
                        "store_type": self._store_type,
                        "operation": "list_namespaces",
                        "agent_name": self._agent_name,
                    }
                )
            
            results = self._base_store.list_namespaces(
                prefix=prefix, suffix=suffix, max_depth=max_depth, limit=limit, offset=offset
            )
            
            elapsed_ms = (time.time() - start_time) * 1000
            
            if span:
                span.update(output={
                    "status": "success",
                    "namespaces_count": len(results),
                    "namespaces": [list(ns) for ns in results[:MAX_RESULTS_TO_SHOW]],
                    "list_time_ms": round(elapsed_ms, 2),
                })
                span.end()
            
            logger.info(f"[MemoryTracing] Store.list_namespaces completed: agent={self._agent_name}, count={len(results)}, time={elapsed_ms:.2f}ms")
            return results
            
        except Exception as e:
            elapsed_ms = (time.time() - start_time) * 1000
            
            if span:
                span.update(
                    output={"error": str(e), "status": "failed", "list_time_ms": round(elapsed_ms, 2)},
                    level="ERROR",
                    status_message=str(e),
                )
                span.end()
            
            logger.error(f"[MemoryTracing] Store.list_namespaces failed: agent={self._agent_name}, error={e}")
            raise

    def batch(self, ops: Iterable[Any]) -> list[Any]:
        """Execute batch operations with Langfuse tracing.
        
        Args:
            ops: Iterable of operations to execute
            
        Returns:
            List of results
        """
        start_time = time.time()
        span = None
        ops_list = list(ops)
        
        try:
            if self._langfuse:
                input_data = {
                    "operation": "batch",
                    "ops_count": len(ops_list),
                    "agent": self._agent_name,
                    "store_type": self._store_type,
                }
                
                span = self._langfuse.start_span(
                    name=f"langgraph_store_batch/{self._store_type}",
                    input=input_data,
                    metadata={
                        "store_type": self._store_type,
                        "operation": "batch",
                        "agent_name": self._agent_name,
                    }
                )
            
            results = self._base_store.batch(ops_list)
            
            elapsed_ms = (time.time() - start_time) * 1000
            
            if span:
                span.update(output={
                    "status": "success",
                    "results_count": len(results) if results else 0,
                    "batch_time_ms": round(elapsed_ms, 2),
                })
                span.end()
            
            logger.info(f"[MemoryTracing] Store.batch completed: agent={self._agent_name}, ops={len(ops_list)}, time={elapsed_ms:.2f}ms")
            return results
            
        except Exception as e:
            elapsed_ms = (time.time() - start_time) * 1000
            
            if span:
                span.update(
                    output={"error": str(e), "status": "failed", "batch_time_ms": round(elapsed_ms, 2)},
                    level="ERROR",
                    status_message=str(e),
                )
                span.end()
            
            logger.error(f"[MemoryTracing] Store.batch failed: agent={self._agent_name}, error={e}")
            raise

    async def abatch(self, ops: Iterable[Any]) -> list[Any]:
        """Execute async batch operations with Langfuse tracing.
        
        Args:
            ops: Iterable of operations to execute
            
        Returns:
            List of results
        """
        start_time = time.time()
        span = None
        ops_list = list(ops)
        
        try:
            if self._langfuse:
                input_data = {
                    "operation": "abatch",
                    "ops_count": len(ops_list),
                    "agent": self._agent_name,
                    "store_type": self._store_type,
                }
                
                span = self._langfuse.start_span(
                    name=f"langgraph_store_abatch/{self._store_type}",
                    input=input_data,
                    metadata={
                        "store_type": self._store_type,
                        "operation": "abatch",
                        "agent_name": self._agent_name,
                    }
                )
            
            results = await self._base_store.abatch(ops_list)
            
            elapsed_ms = (time.time() - start_time) * 1000
            
            if span:
                span.update(output={
                    "status": "success",
                    "results_count": len(results) if results else 0,
                    "batch_time_ms": round(elapsed_ms, 2),
                })
                span.end()
            
            logger.info(f"[MemoryTracing] Store.abatch completed: agent={self._agent_name}, ops={len(ops_list)}, time={elapsed_ms:.2f}ms")
            return results
            
        except Exception as e:
            elapsed_ms = (time.time() - start_time) * 1000
            
            if span:
                span.update(
                    output={"error": str(e), "status": "failed", "batch_time_ms": round(elapsed_ms, 2)},
                    level="ERROR",
                    status_message=str(e),
                )
                span.end()
            
            logger.error(f"[MemoryTracing] Store.abatch failed: agent={self._agent_name}, error={e}")
            raise

    def setup(self) -> None:
        """Setup the store (proxy to base store)."""
        if hasattr(self._base_store, 'setup'):
            self._base_store.setup()


def create_traced_store(
    base_store: Optional[BaseStore],
    agent_name: str = "unknown",
    store_type: str = "langgraph_store",
) -> Optional[BaseStore]:
    """Create a traced store wrapper for a LangGraph BaseStore instance.
    
    Args:
        base_store: The underlying BaseStore instance to wrap (or None)
        agent_name: Name of the agent using this store
        store_type: Type identifier for the store
        
    Returns:
        TracedStore instance if base_store is provided, otherwise None
    """
    if base_store is None:
        logger.warning(f"[MemoryTracing] No base store provided for {agent_name}, memory tracing disabled")
        return None
    
    return TracedStore(
        base_store=base_store,
        agent_name=agent_name,
        store_type=store_type,
    )
