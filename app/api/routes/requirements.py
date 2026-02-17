from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.db.deps import get_db
from app.models.enums import UserRole
from app.models.requirement import Requirement
from app.models.user import User
from app.schemas.requirement import RequirementCreate, RequirementOut, RequirementUpdate

router = APIRouter()


@router.get("/", response_model=list[RequirementOut])
def list_requirements(
    q: str | None = None,
    title: str | None = None,
    status: str | None = None,
    priority: str | None = None,
    company_id: int | None = None,
    recruiter_id: int | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Requirement).options(joinedload(Requirement.company))
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        query = query.filter(Requirement.tenant_id == current_user.tenant_id)

    if title:
        query = query.filter(Requirement.title.ilike(f"%{title.strip()}%"))
    if status:
        query = query.filter(Requirement.status.ilike(f"%{status.strip()}%"))
    if priority:
        query = query.filter(Requirement.priority.ilike(f"%{priority.strip()}%"))
    if company_id:
        query = query.filter(Requirement.company_id == company_id)
    if recruiter_id:
        query = query.filter(Requirement.recruiter_id == recruiter_id)

    if q:
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Requirement.title.ilike(term),
                Requirement.status.ilike(term),
                Requirement.priority.ilike(term),
            )
        )
    return query.all()


@router.post("/", response_model=RequirementOut)
def create_requirement(
    payload: RequirementCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    data = payload.model_dump()
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        data["tenant_id"] = current_user.tenant_id
    requirement = Requirement(**data)
    db.add(requirement)
    db.commit()
    db.refresh(requirement)
    return requirement


@router.get("/{requirement_id}", response_model=RequirementOut)
def get_requirement(
    requirement_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    requirement = db.query(Requirement).get(requirement_id)
    if not requirement:
        raise HTTPException(status_code=404, detail="Requirement not found")
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        if requirement.tenant_id != current_user.tenant_id:
            raise HTTPException(status_code=404, detail="Requirement not found")
    return requirement


@router.put("/{requirement_id}", response_model=RequirementOut)
def update_requirement(
    requirement_id: int,
    payload: RequirementUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    requirement = db.query(Requirement).get(requirement_id)
    if not requirement:
        raise HTTPException(status_code=404, detail="Requirement not found")
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        if requirement.tenant_id != current_user.tenant_id:
            raise HTTPException(status_code=404, detail="Requirement not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(requirement, key, value)
    db.commit()
    db.refresh(requirement)
    return requirement


@router.delete("/{requirement_id}", status_code=204)
def delete_requirement(
    requirement_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    requirement = db.query(Requirement).get(requirement_id)
    if not requirement:
        raise HTTPException(status_code=404, detail="Requirement not found")
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        if requirement.tenant_id != current_user.tenant_id:
            raise HTTPException(status_code=404, detail="Requirement not found")
    db.delete(requirement)
    db.commit()
    return None
