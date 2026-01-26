"""AutoGen Memory Tracing Module with Langfuse Integration

This module provides a wrapper for AutoGen's Memory implementations (e.g., ChromaDBVectorMemory)
to trace memory operations (query, add, update_context, clear, close) as Langfuse spans.
"""

import logging
import time
from typing import Any, List, Optional, Sequence

from autogen_core.memory import Memory, MemoryContent, MemoryQueryResult, UpdateContextResult
from autogen_core.model_context import ChatCompletionContext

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


def _format_memory_content(content: Any, max_len: int = MAX_CONTENT_LENGTH) -> dict:
    """Format MemoryContent for tracing output with full detail."""
    if content is None:
        return {"content": None}
    
    try:
        if isinstance(content, MemoryContent):
            result = {
                "content_text": _truncate(str(content.content), max_len),
                "content_length": len(str(content.content)) if content.content else 0,
            }
            if hasattr(content, 'mime_type') and content.mime_type:
                result["mime_type"] = str(content.mime_type)
            if hasattr(content, 'metadata') and content.metadata:
                result["metadata"] = _safe_serialize(content.metadata)
            if hasattr(content, 'source') and content.source:
                result["source"] = str(content.source)
            return result
        elif isinstance(content, (list, tuple)):
            items = []
            for i, item in enumerate(content[:MAX_RESULTS_TO_SHOW]):
                item_data = _format_memory_content(item, max_len=1000)
                item_data["index"] = i
                items.append(item_data)
            return {
                "items": items,
                "total_count": len(content),
                "showing": min(len(content), MAX_RESULTS_TO_SHOW),
            }
        else:
            return {"content_text": _truncate(str(content), max_len)}
    except Exception as e:
        return {"content_text": str(content)[:500], "format_error": str(e)}


def _format_query_results(results: Any) -> dict:
    """Format MemoryQueryResult for tracing output with full detail."""
    if results is None:
        return {"results": None, "results_count": 0}
    
    try:
        if isinstance(results, MemoryQueryResult):
            formatted_results = []
            result_list = results.results if hasattr(results, 'results') else []
            
            for i, item in enumerate(result_list[:MAX_RESULTS_TO_SHOW]):
                formatted_item = {
                    "index": i,
                    "content_text": _truncate(str(item.content) if hasattr(item, 'content') else str(item), 1500),
                    "content_length": len(str(item.content)) if hasattr(item, 'content') and item.content else 0,
                }
                if hasattr(item, 'score') and item.score is not None:
                    formatted_item["relevance_score"] = round(float(item.score), 4)
                if hasattr(item, 'metadata') and item.metadata:
                    formatted_item["metadata"] = _safe_serialize(item.metadata)
                if hasattr(item, 'mime_type') and item.mime_type:
                    formatted_item["mime_type"] = str(item.mime_type)
                if hasattr(item, 'source') and item.source:
                    formatted_item["source"] = str(item.source)
                formatted_results.append(formatted_item)
            
            return {
                "results_count": len(result_list),
                "results_shown": len(formatted_results),
                "results": formatted_results,
                "has_more": len(result_list) > MAX_RESULTS_TO_SHOW,
            }
        else:
            return {"results_raw": _truncate(str(results)), "results_count": 1}
    except Exception as e:
        return {"results_raw": str(results)[:500], "format_error": str(e), "results_count": 0}


def _extract_context_summary(model_context: Any) -> dict:
    """Extract a summary of the model context for tracing."""
    try:
        summary = {"context_type": type(model_context).__name__}
        
        # Try to get messages from context
        if hasattr(model_context, 'messages'):
            messages = model_context.messages
            if callable(messages):
                messages = messages()
            if isinstance(messages, list):
                summary["message_count"] = len(messages)
                # Get last few messages as context
                recent_messages = []
                for msg in messages[-3:]:
                    msg_summary = {"type": type(msg).__name__}
                    if hasattr(msg, 'content'):
                        content = str(msg.content)
                        msg_summary["content_preview"] = _truncate(content, 500)
                        msg_summary["content_length"] = len(content)
                    if hasattr(msg, 'role'):
                        msg_summary["role"] = str(msg.role)
                    if hasattr(msg, 'source'):
                        msg_summary["source"] = str(msg.source)
                    recent_messages.append(msg_summary)
                summary["recent_messages"] = recent_messages
        
        # Try to extract any query-related info
        if hasattr(model_context, 'get_last_message'):
            try:
                last_msg = model_context.get_last_message()
                if last_msg and hasattr(last_msg, 'content'):
                    summary["last_message_preview"] = _truncate(str(last_msg.content), 800)
            except Exception:
                pass
        
        return summary
    except Exception as e:
        return {"context_type": "unknown", "extraction_error": str(e)}


def _format_memories_detail(memories: Any) -> dict:
    """Format retrieved memories with full detail for tracing."""
    if memories is None:
        return {"memories": None, "count": 0}
    
    try:
        if isinstance(memories, MemoryQueryResult):
            result_list = memories.results if hasattr(memories, 'results') else []
            formatted = []
            
            for i, mem in enumerate(result_list[:MAX_RESULTS_TO_SHOW]):
                mem_data = {
                    "index": i,
                    "content_text": _truncate(str(mem.content) if hasattr(mem, 'content') else str(mem), 2000),
                    "content_length": len(str(mem.content)) if hasattr(mem, 'content') and mem.content else 0,
                }
                if hasattr(mem, 'score') and mem.score is not None:
                    mem_data["relevance_score"] = round(float(mem.score), 4)
                if hasattr(mem, 'metadata') and mem.metadata:
                    mem_data["metadata"] = _safe_serialize(mem.metadata)
                if hasattr(mem, 'mime_type') and mem.mime_type:
                    mem_data["mime_type"] = str(mem.mime_type)
                formatted.append(mem_data)
            
            return {
                "count": len(result_list),
                "shown": len(formatted),
                "memories": formatted,
            }
        else:
            return {"memories_raw": _truncate(str(memories), 1000), "count": 1}
    except Exception as e:
        return {"extraction_error": str(e), "count": 0}


class TracedMemory(Memory):
    """Wrapper class that adds Langfuse tracing to any AutoGen Memory implementation.
    
    This class wraps an existing Memory instance (e.g., ChromaDBVectorMemory) and
    traces all memory operations to Langfuse for observability.
    
    Usage:
        from autogen_ext.memory.chromadb import ChromaDBVectorMemory
        from langfuse import Langfuse
        
        langfuse = Langfuse(...)
        base_memory = ChromaDBVectorMemory(config=...)
        traced_memory = TracedMemory(base_memory, langfuse, agent_name="researcher")
        
        # Use traced_memory in AssistantAgent
        agent = AssistantAgent(..., memory=[traced_memory])
    """
    
    def __init__(
        self, 
        base_memory: Memory, 
        langfuse_client: Any,
        agent_name: str = "unknown",
        memory_type: str = "autogen",
    ):
        """Initialize the traced memory wrapper.
        
        Args:
            base_memory: The underlying Memory instance to wrap
            langfuse_client: Initialized Langfuse client instance
            agent_name: Name of the agent using this memory (for tracing context)
            memory_type: Type identifier for the memory (e.g., "chromadb", "autogen")
        """
        self._base_memory = base_memory
        self._langfuse = langfuse_client
        self._agent_name = agent_name
        self._memory_type = memory_type
        
        logger.info(f"[MemoryTracing] TracedMemory initialized for agent '{agent_name}' with {memory_type}")
    
    @property
    def name(self) -> str:
        """Return the name of the underlying memory."""
        if hasattr(self._base_memory, 'name'):
            return self._base_memory.name
        return f"traced_{self._memory_type}"
    
    async def query(
        self,
        query: str,
        cancellation_token: Optional[Any] = None,
        **kwargs: Any,
    ) -> MemoryQueryResult:
        """Query the memory store with Langfuse tracing.
        
        Args:
            query: The query string to search for
            cancellation_token: Optional cancellation token
            **kwargs: Additional arguments passed to the base memory
            
        Returns:
            MemoryQueryResult with matching entries
        """
        start_time = time.time()
        span = None
        
        try:
            # Start Langfuse span with full query text
            if self._langfuse:
                input_data = {
                    "query_text": query,  # Full query text for tracing
                    "query_length": len(query) if query else 0,
                    "agent": self._agent_name,
                    "memory_type": self._memory_type,
                }
                if kwargs:
                    input_data["query_params"] = _safe_serialize(kwargs)
                
                span = self._langfuse.start_span(
                    name=f"memory_query/{self._memory_type}",
                    input=input_data,
                    metadata={
                        "memory_type": self._memory_type,
                        "operation": "query",
                        "agent_name": self._agent_name,
                        "query_length": len(query) if query else 0,
                    }
                )
            
            # Execute the actual query
            result = await self._base_memory.query(query, cancellation_token, **kwargs)
            
            elapsed_ms = (time.time() - start_time) * 1000
            
            # Update span with detailed results
            if span:
                output_data = _format_query_results(result)
                output_data["query_time_ms"] = round(elapsed_ms, 2)
                output_data["status"] = "success"
                
                span.update(output=output_data)
                span.end()
            
            results_count = len(result.results) if hasattr(result, 'results') and result.results else 0
            logger.info(f"[MemoryTracing] Query completed: agent={self._agent_name}, results={results_count}, time={elapsed_ms:.2f}ms")
            
            return result
            
        except Exception as e:
            elapsed_ms = (time.time() - start_time) * 1000
            
            if span:
                span.update(
                    output={"error": str(e), "status": "failed", "query_time_ms": round(elapsed_ms, 2)},
                    level="ERROR",
                    status_message=str(e),
                )
                span.end()
            
            logger.error(f"[MemoryTracing] Query failed: agent={self._agent_name}, error={e}")
            raise
    
    async def add(
        self,
        content: MemoryContent | Sequence[MemoryContent],
        cancellation_token: Optional[Any] = None,
        **kwargs: Any,
    ) -> None:
        """Add content to memory with Langfuse tracing.
        
        Args:
            content: Content to add to memory
            cancellation_token: Optional cancellation token
            **kwargs: Additional arguments passed to the base memory
        """
        start_time = time.time()
        span = None
        
        try:
            # Prepare detailed input data for tracing
            if isinstance(content, (list, tuple)):
                content_count = len(content)
                formatted_content = _format_memory_content(content, max_len=2000)
                total_content_length = sum(
                    len(str(c.content)) if hasattr(c, 'content') else len(str(c)) 
                    for c in content
                )
            else:
                content_count = 1
                formatted_content = _format_memory_content(content, max_len=2000)
                total_content_length = len(str(content.content)) if hasattr(content, 'content') else len(str(content))
            
            # Start Langfuse span with detailed content
            if self._langfuse:
                input_data = {
                    "operation": "add_to_memory",
                    "agent": self._agent_name,
                    "memory_type": self._memory_type,
                    "content_count": content_count,
                    "total_content_length": total_content_length,
                    "content_detail": formatted_content,
                }
                
                span = self._langfuse.start_span(
                    name=f"memory_add/{self._memory_type}",
                    input=input_data,
                    metadata={
                        "memory_type": self._memory_type,
                        "operation": "add",
                        "agent_name": self._agent_name,
                        "content_count": content_count,
                        "total_content_length": total_content_length,
                    }
                )
            
            # Execute the actual add (ChromaDBVectorMemory doesn't accept **kwargs)
            # ChromaDBVectorMemory only accepts single MemoryContent, so add items one by one
            if isinstance(content, (list, tuple)):
                for item in content:
                    await self._base_memory.add(item, cancellation_token)
            else:
                await self._base_memory.add(content, cancellation_token)
            
            elapsed_ms = (time.time() - start_time) * 1000
            
            # Update span with success and summary
            if span:
                span.update(output={
                    "status": "success",
                    "items_added": content_count,
                    "total_content_length": total_content_length,
                    "save_time_ms": round(elapsed_ms, 2),
                })
                span.end()
            
            logger.info(f"[MemoryTracing] Add completed: agent={self._agent_name}, items={content_count}, time={elapsed_ms:.2f}ms")
            
        except Exception as e:
            elapsed_ms = (time.time() - start_time) * 1000
            
            if span:
                span.update(
                    output={"error": str(e), "status": "failed", "save_time_ms": round(elapsed_ms, 2)},
                    level="ERROR",
                    status_message=str(e),
                )
                span.end()
            
            logger.error(f"[MemoryTracing] Add failed: agent={self._agent_name}, error={e}")
            raise
    
    async def update_context(
        self,
        model_context: ChatCompletionContext,
        cancellation_token: Optional[Any] = None,
        **kwargs: Any,
    ) -> UpdateContextResult:
        """Update agent context with memory content, with Langfuse tracing.
        
        This is called by AssistantAgent before each LLM call to inject relevant memory.
        
        Args:
            model_context: The agent's model context to update
            cancellation_token: Optional cancellation token
            **kwargs: Additional arguments passed to the base memory
            
        Returns:
            UpdateContextResult with details about what was added
        """
        start_time = time.time()
        span = None
        
        try:
            # Extract context info before memory retrieval for detailed tracing
            context_before = _extract_context_summary(model_context)
            
            # Start Langfuse span with detailed input
            if self._langfuse:
                input_data = {
                    "agent": self._agent_name,
                    "operation": "update_context",
                    "memory_type": self._memory_type,
                    "context_before": context_before,
                }
                
                span = self._langfuse.start_span(
                    name=f"memory_update_context/{self._memory_type}",
                    input=input_data,
                    metadata={
                        "memory_type": self._memory_type,
                        "operation": "update_context",
                        "agent_name": self._agent_name,
                        "message_count_before": context_before.get("message_count", 0),
                    }
                )
            
            # Execute the actual update_context (ChromaDBVectorMemory only takes model_context)
            result = await self._base_memory.update_context(model_context)
            
            elapsed_ms = (time.time() - start_time) * 1000
            
            # Format result for detailed output
            if span:
                output_data = {
                    "status": "success",
                    "update_time_ms": round(elapsed_ms, 2),
                }
                
                # Extract detailed memories information
                if hasattr(result, 'memories') and result.memories:
                    memories_detail = _format_memories_detail(result.memories)
                    output_data["retrieved_memories"] = memories_detail
                    output_data["memories_count"] = memories_detail.get("count", 0)
                else:
                    output_data["memories_count"] = 0
                    output_data["retrieved_memories"] = {"count": 0, "memories": []}
                
                if hasattr(result, 'memories_used') and result.memories_used is not None:
                    output_data["memories_used"] = result.memories_used
                
                span.update(output=output_data)
                span.end()
            
            memories_list = result.memories.results if hasattr(result, 'memories') and result.memories and hasattr(result.memories, 'results') else []
            memories_count = len(memories_list)
            logger.info(f"[MemoryTracing] UpdateContext completed: agent={self._agent_name}, memories={memories_count}, time={elapsed_ms:.2f}ms")
            
            return result
            
        except Exception as e:
            elapsed_ms = (time.time() - start_time) * 1000
            
            if span:
                span.update(
                    output={"error": str(e), "status": "failed", "update_time_ms": round(elapsed_ms, 2)},
                    level="ERROR",
                    status_message=str(e),
                )
                span.end()
            
            logger.error(f"[MemoryTracing] UpdateContext failed: agent={self._agent_name}, error={e}")
            raise
    
    async def clear(self) -> None:
        """Clear all memory entries with Langfuse tracing."""
        start_time = time.time()
        span = None
        
        try:
            if self._langfuse:
                span = self._langfuse.start_span(
                    name=f"memory_clear/{self._memory_type}",
                    input={"agent": self._agent_name, "operation": "clear"},
                    metadata={
                        "memory_type": self._memory_type,
                        "operation": "clear",
                        "agent_name": self._agent_name,
                    }
                )
            
            await self._base_memory.clear()
            
            elapsed_ms = (time.time() - start_time) * 1000
            
            if span:
                span.update(output={
                    "status": "success",
                    "clear_time_ms": round(elapsed_ms, 2),
                })
                span.end()
            
            logger.info(f"[MemoryTracing] Clear completed: agent={self._agent_name}, time={elapsed_ms:.2f}ms")
            
        except Exception as e:
            elapsed_ms = (time.time() - start_time) * 1000
            
            if span:
                span.update(
                    output={"error": str(e), "status": "failed"},
                    level="ERROR",
                    status_message=str(e),
                )
                span.end()
            
            logger.error(f"[MemoryTracing] Clear failed: agent={self._agent_name}, error={e}")
            raise
    
    async def close(self) -> None:
        """Close memory resources with Langfuse tracing."""
        start_time = time.time()
        span = None
        
        try:
            if self._langfuse:
                span = self._langfuse.start_span(
                    name=f"memory_close/{self._memory_type}",
                    input={"agent": self._agent_name, "operation": "close"},
                    metadata={
                        "memory_type": self._memory_type,
                        "operation": "close",
                        "agent_name": self._agent_name,
                    }
                )
            
            await self._base_memory.close()
            
            elapsed_ms = (time.time() - start_time) * 1000
            
            if span:
                span.update(output={
                    "status": "success",
                    "close_time_ms": round(elapsed_ms, 2),
                })
                span.end()
            
            logger.info(f"[MemoryTracing] Close completed: agent={self._agent_name}, time={elapsed_ms:.2f}ms")
            
        except Exception as e:
            elapsed_ms = (time.time() - start_time) * 1000
            
            if span:
                span.update(
                    output={"error": str(e), "status": "failed"},
                    level="ERROR",
                    status_message=str(e),
                )
                span.end()
            
            logger.error(f"[MemoryTracing] Close failed: agent={self._agent_name}, error={e}")
            raise


# Factory function for easy integration
def create_traced_memory(
    base_memory: Memory,
    langfuse_client: Any,
    agent_name: str = "unknown",
    memory_type: str = "chromadb",
) -> TracedMemory:
    """Create a traced memory wrapper for an AutoGen Memory instance.
    
    Args:
        base_memory: The underlying Memory instance to wrap
        langfuse_client: Initialized Langfuse client (or None to disable tracing)
        agent_name: Name of the agent using this memory
        memory_type: Type identifier for the memory
        
    Returns:
        TracedMemory instance if langfuse_client is provided, otherwise base_memory
    """
    if langfuse_client is None:
        logger.warning(f"[MemoryTracing] No Langfuse client provided for {agent_name}, memory tracing disabled")
        return base_memory
    
    return TracedMemory(
        base_memory=base_memory,
        langfuse_client=langfuse_client,
        agent_name=agent_name,
        memory_type=memory_type,
    )
