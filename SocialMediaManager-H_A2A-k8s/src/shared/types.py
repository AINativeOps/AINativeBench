from typing import List, Optional
from pydantic import BaseModel, Field


# ============================================================================
# Shakespeare X Post Data Models
# ============================================================================

class TopicAnalysis(BaseModel):
    """Topic analysis result"""
    insights: str = Field(description="Deep analysis insights of the topic")
    keywords: List[str] = Field(default_factory=list, description="List of keywords")
    complexity: str = Field(default="Medium", description="Complexity level: Low/Medium/High")
    creative_angles: Optional[str] = Field(default=None, description="Creative angle suggestions")


class XPostContent(BaseModel):
    """X post content"""
    content: str = Field(description="Post text content")
    character_count: int = Field(description="Character count")


class ReviewResult(BaseModel):
    """Review result"""
    valid: bool = Field(description="Whether passed validation")
    feedback: str = Field(description="Feedback comments")
    issues: Optional[List[str]] = Field(default=None, description="List of specific issues")


class XPostRequest(BaseModel):
    """X post generation request"""
    topic: str
    topic_insights: Optional[str] = None
    feedback: Optional[str] = None


class XPostMetadata(BaseModel):
    """Metadata about the generated X post"""
    run_id: str
    topic: str
    status: str  # success/failed
    retry_count: int
    max_retries: int
    valid: bool
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    duration_seconds: float = 0.0
    output_directory: str
