from typing import List
from pydantic import BaseModel


# ============================================================================
# Book Writing Data Models
# ============================================================================

class ChapterOutline(BaseModel):
    """Outline for a single chapter"""
    title: str
    description: str


class BookOutline(BaseModel):
    """Complete book outline with all chapters"""
    chapters: List[ChapterOutline]


class Chapter(BaseModel):
    """Complete chapter content"""
    title: str
    content: str


class BookRequest(BaseModel):
    """Request to write a book"""
    topic: str
    goal: str
    title: str


class BookMetadata(BaseModel):
    """Metadata about the generated book"""
    run_id: str
    title: str
    topic: str
    goal: str
    chapters_count: int
    total_word_count: int
