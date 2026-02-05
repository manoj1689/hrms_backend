from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.deps import get_db
from app.models.enums import InterviewStatus
from app.models.interview import Interview
from app.models.enums import UserRole
from app.models.user import User
from app.schemas.interview import InterviewCreate, InterviewOut, InterviewUpdate

router = APIRouter()


@router.get("/", response_model=list[InterviewOut])
def list_interviews(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    status: InterviewStatus | None = None,
):
    query = db.query(Interview)
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        query = query.filter(Interview.tenant_id == current_user.tenant_id)
    if status is not None:
        query = query.filter(Interview.status == status)
    return query.all()


@router.post("/", response_model=InterviewOut)
def create_interview(
    payload: InterviewCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    data = payload.model_dump()
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        data["tenant_id"] = current_user.tenant_id
    interview = Interview(**data)
    db.add(interview)
    db.commit()
    db.refresh(interview)
    return interview


@router.get("/{interview_id}", response_model=InterviewOut)
def get_interview(
    interview_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    interview = db.query(Interview).get(interview_id)
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        if interview.tenant_id != current_user.tenant_id:
            raise HTTPException(status_code=404, detail="Interview not found")
    return interview


@router.put("/{interview_id}", response_model=InterviewOut)
def update_interview(
    interview_id: int,
    payload: InterviewUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    interview = db.query(Interview).get(interview_id)
    if not interview:
        raise HTTPException(status_code=404, detail="Interview not found")
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        if interview.tenant_id != current_user.tenant_id:
            raise HTTPException(status_code=404, detail="Interview not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(interview, key, value)
    db.commit()
    db.refresh(interview)
    return interview
