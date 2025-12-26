from pydantic import BaseModel
from enum import Enum


# ============================================================================
# Enumerations (Used by MCP Tools)
# ============================================================================

class InterviewStage(Enum):
    """Interview stage enumeration"""
    SCREENING = "Screening"
    TECHNICAL = "Technical Interview"
    BEHAVIORAL = "Behavioral Interview"
    FINAL = "Final Interview"
    COMPLETED = "Interview Completed"


class CommunicationType(Enum):
    """Communication type enumeration"""
    INITIAL_CONTACT = "Initial Contact"
    INTERVIEW_INVITATION = "Interview Invitation"
    FOLLOW_UP = "Follow-up"
    OFFER = "Offer Notification"
    REJECTION = "Rejection Notification"


# ============================================================================
# Recruitment Platform Data Models
# ============================================================================

class RecruitmentMetadata(BaseModel):
    """Metadata about the recruitment workflow run"""
    run_id: str
    test_case: str
    job_title: str
    company_name: str
    candidates_count: int
    execution_time_seconds: float
    status: str
    timestamp: str
