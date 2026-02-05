from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.deps import get_db
from app.models.candidate import Candidate
from app.models.enums import UserRole
from app.models.interview import Interview
from app.models.requirement import Requirement
from app.models.user import User

router = APIRouter()


@router.get("/admin")
def admin_metrics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    candidate_query = db.query(Candidate)
    interview_query = db.query(Interview)
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        candidate_query = candidate_query.filter(Candidate.tenant_id == current_user.tenant_id)
        interview_query = interview_query.filter(Interview.tenant_id == current_user.tenant_id)
    total_candidates = candidate_query.count()
    pending_candidates = candidate_query.count()
    interviews = interview_query.count()
    rejected = 0
    return {
        "total_candidates": total_candidates,
        "pending_candidates": pending_candidates,
        "interviews": interviews,
        "rejected_last_30": rejected,
    }


@router.get("/recruiter")
def recruiter_metrics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    requirement_query = db.query(Requirement)
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        requirement_query = requirement_query.filter(Requirement.tenant_id == current_user.tenant_id)
    assigned_requirements = requirement_query.count()
    candidates_hired = 0
    offers_made = 0
    candidates_rejected = 0
    return {
        "requirements_assigned": assigned_requirements,
        "candidates_hired": candidates_hired,
        "offers_made": offers_made,
        "candidates_rejected": candidates_rejected,
    }
