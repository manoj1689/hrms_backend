from pydantic import BaseModel
from app.models.enums import InterviewStatus


class InterviewBase(BaseModel):
    candidate_id: int
    requirement_id: int | None = None
    recruiter_id: int | None = None
    scheduled_at: str | None = None
    mode: str | None = None
    notes: str | None = None
    status: InterviewStatus | None = None


class InterviewCreate(InterviewBase):
    tenant_id: int


class InterviewUpdate(InterviewBase):
    pass


class InterviewOut(InterviewBase):
    id: int
    tenant_id: int

    class Config:
        from_attributes = True
