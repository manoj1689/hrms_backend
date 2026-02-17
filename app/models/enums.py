import enum


class UserRole(str, enum.Enum):
    super_admin = "super_admin"
    org_admin = "org_admin"
    recruiter = "recruiter"


class RequirementStatus(str, enum.Enum):
    pending = "pending"
    active = "active"
    inactive = "inactive"
    suspended = "suspended"
    closed = "closed"


class RequirementPriority(str, enum.Enum):
    low = "low"
    normal = "normal"
    high = "high"


class CandidateStatus(str, enum.Enum):
    sourced = "sourced"
    screened = "screened"
    submitted = "submitted"
    shortlisted = "shortlisted"
    interview_scheduled = "interview_scheduled"
    selected = "selected"
    offered = "offered"
    joined = "joined"
    rejected = "rejected"
    on_hold = "on_hold"
    pending = "pending"


class InterviewStatus(str, enum.Enum):
    pending = "pending"
    scheduled = "scheduled"
    completed = "completed"
    cancelled = "cancelled"


class BulkUploadStatus(str, enum.Enum):
    processing = "processing"
    paused = "paused"
    completed = "completed"
    failed = "failed"
