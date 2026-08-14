# BookWriter-H_A2A

Shared data models and utilities used across the Book Writing A2A architecture.

## Files

### `types.py`

Book-writing data models (Pydantic):

**ChapterOutline**
```python
class ChapterOutline(BaseModel):
    title: str
    description: str
```
Outline entry for a chapter.

**BookOutline**
```python
class BookOutline(BaseModel):
    chapters: List[ChapterOutline]
```
Complete outline as a list of chapters.

**Chapter**
```python
class Chapter(BaseModel):
    title: str
    content: str
```
Written chapter content in Markdown.

**BookRequest**
```python
class BookRequest(BaseModel):
    topic: str
    goal: str
    title: str
```
Input request for orchestrator.

**BookMetadata**
```python
class BookMetadata(BaseModel):
    run_id: str
    title: str
    topic: str
    goal: str
    chapters_count: int
    total_word_count: int
```
Aggregated metadata saved with results.

### `server_config.py`

Server configuration utilities:

**Functions:**
- `is_port_available(port: int) -> bool`
- `find_free_port(start_port: int = 10001, max_attempts: int = 100, step: int = 1) -> int`
- `update_env_file(env_key: str, env_value: str) -> None`
- `construct_server_url(host: str, port: int, host_override: str | None) -> str`
- `read_env_value(env_key: str, default: str | None = None) -> str | None`

**Usage:**
```python
from shared.server_config import find_free_port, update_env_file

port = find_free_port(10001)
update_env_file("OUTLINE_GENERATOR_URL", f"http://localhost:{port}")
```

## Usage

Import shared types in any module:

```python
from shared.types import Chapter, ChapterOutline, BookOutline, BookRequest, BookMetadata
```

## Design Principles

1. **Type Safety**: Use Pydantic models for clear data contracts
2. **Serialization**: JSON-ready via `.model_dump()` or `json.dumps(model.model_dump())`
3. **Simplicity**: Keep shared types minimal and framework-agnostic
