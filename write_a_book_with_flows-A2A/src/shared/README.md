# Shared Modules

This directory contains shared data types and utilities used across the A2A book writing system.

## Files

### `types.py`

Common Pydantic models used throughout the system for data exchange and validation.

#### Book Structure Models

**`ChapterOutline`**
```python
class ChapterOutline(BaseModel):
    title: str
    description: str
```
Chapter outline from Outline Generator.

**`BookOutline`**
```python
class BookOutline(BaseModel):
    chapters: List[ChapterOutline]
```
Complete book outline with all chapters.

**`ChapterContent`**
```python
class ChapterContent(BaseModel):
    number: int
    title: str
    content: str
```
Individual chapter with Markdown content.

**`BookReview`**
```python
class BookReview(BaseModel):
    overall_assessment: str
    chapter_reviews: List[Dict[str, Any]]
    recommendations: List[str]
```
Editorial review result from Book Reviewer.

#### Context Models

**`ChapterContext`**
```python
class ChapterContext(BaseModel):
    book_topic: str
    total_chapters: int
    previous_chapters: Optional[List[str]] = None
```
Context information for chapter writing.

### `server_config.py`

Server configuration and port management utilities.

**Functions:**

**`find_free_port(start_port: int, max_attempts: int = 100, step: int = 1) -> int`**
- Finds an available port starting from `start_port`
- Tries up to `max_attempts` ports
- Raises `RuntimeError` if no free port found

**`is_port_available(port: int) -> bool`**
- Checks if a port is not in use
- Returns `True` if available, `False` otherwise

**`update_env_file(key: str, value: str) -> None`**
- Updates or creates key-value pair in `.env` file
- Preserves existing content
- Creates file if it doesn't exist

**`construct_server_url(host: str, port: int, host_override: Optional[str] = None) -> str`**
- Builds server URL from host and port
- Supports `HOST_OVERRIDE` for containerized deployments
- Returns full URL string

## Usage Examples

### Import Types

```python
from shared.types import (
    ChapterOutline,
    BookOutline,
    ChapterContent,
    ChapterContext,
    BookReview
)

# Create outline
outline = BookOutline(chapters=[
    ChapterOutline(
        title="Introduction to AI",
        description="Overview of AI trends..."
    ),
    ChapterOutline(
        title="AI in Healthcare",
        description="Medical applications..."
    )
])

# Create chapter content
chapter = ChapterContent(
    number=1,
    title="Introduction to AI",
    content="# Introduction to AI\n\nArtificial intelligence..."
)
```

### Server Configuration

```python
from shared.server_config import (
    find_free_port,
    is_port_available,
    update_env_file,
    construct_server_url
)

# Find available port
port = find_free_port(10001)  # Starts at 10001

# Check specific port
if is_port_available(8123):
    print("Port 8123 is available")

# Update .env file
update_env_file("OUTLINE_GENERATOR_URL", f"http://localhost:{port}")

# Construct URL
server_url = construct_server_url("localhost", port)
# Returns: "http://localhost:10001"

# With host override (for Docker)
server_url = construct_server_url(
    "localhost", 
    port, 
    host_override="http://host.docker.internal"
)
# Returns: "http://host.docker.internal:10001"
```

### Data Serialization

```python
# Pydantic models support JSON serialization
outline_dict = outline.model_dump()
outline_json = outline.model_dump_json()

# Deserialize from dict
outline = BookOutline(**outline_dict)

# Deserialize from JSON
outline = BookOutline.model_validate_json(outline_json)
```

## Design Principles

1. **Type Safety**: Use Pydantic models for validation and type checking
2. **Immutability**: Models are read-only after creation (use `model_copy` for changes)
3. **Validation**: Pydantic automatically validates data types and constraints
4. **Serialization**: Built-in JSON serialization via `model_dump()` and `model_dump_json()`
5. **Documentation**: Models include field descriptions and examples

## Adding New Types

When adding new shared types:

1. **Define in `types.py` using Pydantic `BaseModel`:**
```python
from pydantic import BaseModel, Field
from typing import List, Optional

class NewType(BaseModel):
    """Brief description of purpose.
    
    Attributes:
        field1: Description of field1
        field2: Description of field2
    """
    field1: str = Field(..., description="Field description")
    field2: int = Field(default=0, ge=0, description="Non-negative integer")
    optional_field: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "field1": "example value",
                "field2": 42
            }
        }
```

2. **Add validation if needed:**
```python
from pydantic import validator

class NewType(BaseModel):
    email: str
    
    @validator('email')
    def validate_email(cls, v):
        if '@' not in v:
            raise ValueError('Invalid email format')
        return v.lower()
```

3. **Update this README with usage examples**

4. **Use in A2A servers and orchestrator:**
```python
# In agent_executor.py
from shared.types import NewType

# Parse input
data = NewType(**input_dict)

# Return as output
return data.model_dump()
```

## Server Configuration Best Practices

### Port Management

```python
# A2A server startup
try:
    port = find_free_port(start_port=10001)
except RuntimeError as e:
    logger.error(f"No available ports: {e}")
    sys.exit(1)

# Update .env for orchestrator
update_env_file('SERVER_URL', f'http://localhost:{port}')
```

### Environment Updates

```python
# Disable .env updates (for testing)
if not args.no_update_env:
    update_env_file('SERVER_URL', server_url)
```

### Docker/Container Deployment

```python
# Use HOST_OVERRIDE for container networking
host_override = os.getenv('HOST_OVERRIDE')
server_url = construct_server_url(
    host='localhost',
    port=port,
    host_override=host_override
)
# In container: HOST_OVERRIDE=http://host.docker.internal
```

## Troubleshooting

**Import errors:**
```python
# Make sure to import from shared, not from src.shared
from shared.types import BookOutline  # Correct
# from src.shared.types import BookOutline  # Wrong
```

**Pydantic validation errors:**
```python
# Check field types match
try:
    outline = BookOutline(**data)
except ValidationError as e:
    print(e.json())  # Detailed error information
```

**Port conflicts:**
```python
# Increase max_attempts or change start_port
port = find_free_port(start_port=10010, max_attempts=200)
```

## Additional Resources

- [Pydantic Documentation](https://docs.pydantic.dev) - Data validation
- Main README for architecture overview
- `../a2a_servers/README.md` for server usage
- `../orchestrator/README.md` for workflow details
