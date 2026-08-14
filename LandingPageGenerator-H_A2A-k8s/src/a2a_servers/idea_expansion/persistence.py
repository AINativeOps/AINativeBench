"""Persistence module for LangGraph short-term and long-term memory.

This module provides unified paths for:
- Short-term memory (checkpointer): thread-scoped state persistence
- Long-term memory (store): cross-thread shared memory with embeddings

All paths are fixed to <PROJECT_ROOT>/.langgraph/ to ensure:
- All test cases share the same long-term memory database
- Short-term memory is isolated by thread_id but uses the same DB file
"""

import os
import sqlite3
from pathlib import Path
from typing import Optional

from langchain_openai import OpenAIEmbeddings
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from contextlib import asynccontextmanager
from typing import AsyncIterator
from langgraph.store.base import BaseStore

# Try to import SqliteStore - it may be in different locations depending on version
try:
    from langgraph.store.sqlite import SqliteStore
    _SQLITE_STORE_AVAILABLE = True
except ImportError:
    try:
        from langgraph.checkpoint.sqlite import SqliteStore
        _SQLITE_STORE_AVAILABLE = True
    except ImportError:
        SqliteStore = None
        _SQLITE_STORE_AVAILABLE = False


def _find_project_root() -> Path:
    """Find project root by looking for pyproject.toml or .git directory.
    
    Returns:
        Path to project root directory
    """
    current = Path(__file__).resolve().parent
    
    # Walk up to find pyproject.toml or .git
    for _ in range(10):  # Max 10 levels up
        if (current / "pyproject.toml").exists():
            return current
        if (current / ".git").exists():
            return current
        parent = current.parent
        if parent == current:
            break
        current = parent
    
    # Fallback: use the a2a_servers parent (src) parent (project root)
    return Path(__file__).resolve().parent.parent.parent.parent


# Project root and data directory
PROJECT_ROOT = _find_project_root()
DATA_DIR = PROJECT_ROOT / ".langgraph"

# Ensure data directory exists
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Fixed database paths
# CHECKPOINT_DB: Short-term memory - thread-scoped state persistence
CHECKPOINT_DB = DATA_DIR / "checkpoints.sqlite"

# LONG_TERM_DB: Long-term memory - cross-thread shared memory
# All test cases in this project share this database for consistent memory across sessions
LONG_TERM_DB = DATA_DIR / "long_term_memory.sqlite"

# Long-term memory namespace for project-wide sharing
# All tests and sessions use this namespace to share memories
MEMORY_NAMESPACE = ("project_memory", "idea_expansion")

# Module-level cache to keep context managers alive and prevent connection closure
_store_ctx_mgr = None
_store_instance = None


@asynccontextmanager
async def get_checkpointer() -> AsyncIterator[AsyncSqliteSaver]:
    """Create an AsyncSqliteSaver checkpointer for short-term memory.
    
    Yields:
        AsyncSqliteSaver instance connected to CHECKPOINT_DB
        
    Usage:
        async with get_checkpointer() as checkpointer:
            # use checkpointer here
    """
    async with AsyncSqliteSaver.from_conn_string(str(CHECKPOINT_DB)) as checkpointer:
        yield checkpointer


def get_embeddings() -> OpenAIEmbeddings:
    """Create OpenAI embeddings for long-term memory semantic search.
    
    Uses text-embedding-3-small with 1536 dimensions.
    API key is read from OPENAI_API_KEY environment variable.
    
    Returns:
        OpenAIEmbeddings instance
    """
    return OpenAIEmbeddings(
        model="text-embedding-3-small",
        dimensions=1536,
    )


def get_store() -> Optional[BaseStore]:
    """Create a SqliteStore for long-term memory.
    
    Returns:
        SqliteStore instance connected to LONG_TERM_DB with embeddings configured,
        or None if SqliteStore is not available
        
    Note:
        SqliteStore.from_conn_string() returns a context manager.
        We store it in module-level variable to prevent garbage collection.
    """
    global _store_ctx_mgr, _store_instance
    
    # Return cached instance if available
    if _store_instance is not None:
        return _store_instance
    
    if not _SQLITE_STORE_AVAILABLE or SqliteStore is None:
        return None
    
    try:
        embed = get_embeddings()
        
        # Try different initialization methods based on SqliteStore version
        try:
            # Newer API: from_conn_string returns Iterator[SqliteStore]
            # Store context manager at module level to prevent garbage collection
            _store_ctx_mgr = SqliteStore.from_conn_string(
                str(LONG_TERM_DB),
                index={"embed": embed, "dims": 1536}
            )
            _store_instance = _store_ctx_mgr.__enter__()
        except (AttributeError, TypeError):
            # Older API: direct constructor
            conn = sqlite3.connect(str(LONG_TERM_DB), check_same_thread=False)
            _store_instance = SqliteStore(conn, index={"embed": embed, "dims": 1536})
        
        # Setup tables - MUST be called before any operations
        if hasattr(_store_instance, 'setup'):
            _store_instance.setup()
        
        return _store_instance
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"Failed to create SqliteStore: {e}")
        return None


def get_memory_namespace() -> tuple:
    """Get the fixed namespace for long-term memory.
    
    Returns:
        Tuple representing the memory namespace
    """
    return MEMORY_NAMESPACE
