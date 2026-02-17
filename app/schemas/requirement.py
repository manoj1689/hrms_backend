from pydantic import BaseModel
from app.models.enums import RequirementPriority, RequirementStatus


class RequirementBase(BaseModel):
    company_id: int
    title: str
    description: str | None = None
    skills: list[str] | None = None
    min_exp: int | None = None
    max_exp: int | None = None
    positions: int | None = None
    filled: int | None = None
    requirement_date: str | None = None
    validity_days: int | None = None
    status: RequirementStatus | None = None
    priority: RequirementPriority | None = None
    recruiter_id: int | None = None


class RequirementCreate(RequirementBase):
    tenant_id: int


class RequirementUpdate(RequirementBase):
    pass


class RequirementOut(RequirementBase):
    id: int
    tenant_id: int
    company_name: str | None = None

    class Config:
        from_attributes = True
