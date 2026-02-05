from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.deps import get_db
from app.models.enums import UserRole
from app.models.requirement import Requirement
from app.models.user import User
from app.schemas.user import UserCreate, UserOut, UserUpdate
from app.services.security import hash_password

router = APIRouter()


@router.get("/", response_model=list[UserOut])
def list_recruiters(
    q: str | None = None,
    name: str | None = None,
    email: str | None = None,
    phone: str | None = None,
    is_active: bool | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(User).filter(User.role == UserRole.recruiter)
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        query = query.filter(User.tenant_id == current_user.tenant_id)

    if name:
        name_term = f"%{name.strip()}%"
        query = query.filter(or_(User.first_name.ilike(name_term), User.last_name.ilike(name_term)))
    if email:
        query = query.filter(User.email.ilike(f"%{email.strip()}%"))
    if phone:
        query = query.filter(User.phone.ilike(f"%{phone.strip()}%"))
    if is_active is not None:
        query = query.filter(User.is_active == is_active)

    if q:
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                User.first_name.ilike(term),
                User.last_name.ilike(term),
                User.email.ilike(term),
                User.phone.ilike(term),
            )
        )
    return query.all()


@router.post("/", response_model=UserOut)
def create_recruiter(
    payload: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tenant_id = payload.tenant_id
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        tenant_id = current_user.tenant_id
    user = User(
        tenant_id=tenant_id,
        role=payload.role or UserRole.recruiter,
        email=payload.email,
        password_hash=hash_password(payload.password),
        first_name=payload.first_name,
        last_name=payload.last_name,
        phone=payload.phone,
        is_active=payload.is_active if payload.is_active is not None else True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.get("/{recruiter_id}", response_model=UserOut)
def get_recruiter(
    recruiter_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    recruiter = db.query(User).get(recruiter_id)
    if not recruiter:
        raise HTTPException(status_code=404, detail="Recruiter not found")
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        if recruiter.tenant_id != current_user.tenant_id:
            raise HTTPException(status_code=404, detail="Recruiter not found")
    return recruiter


@router.put("/{recruiter_id}", response_model=UserOut)
def update_recruiter(
    recruiter_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    recruiter = db.query(User).get(recruiter_id)
    if not recruiter:
        raise HTTPException(status_code=404, detail="Recruiter not found")
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        if recruiter.tenant_id != current_user.tenant_id:
            raise HTTPException(status_code=404, detail="Recruiter not found")
    updates = payload.model_dump(exclude_unset=True)
    password = updates.pop("password", None)
    if password:
        recruiter.password_hash = hash_password(password)
    for key, value in updates.items():
        setattr(recruiter, key, value)
    db.commit()
    db.refresh(recruiter)
    return recruiter


@router.delete("/{recruiter_id}", status_code=204)
def delete_recruiter(
    recruiter_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    recruiter = db.query(User).get(recruiter_id)
    if not recruiter:
        raise HTTPException(status_code=404, detail="Recruiter not found")
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        if recruiter.tenant_id != current_user.tenant_id:
            raise HTTPException(status_code=404, detail="Recruiter not found")
    has_requirements = (
        db.query(Requirement.id).filter(Requirement.recruiter_id == recruiter_id).first() is not None
    )
    if has_requirements:
        raise HTTPException(
            status_code=409,
            detail="Recruiter has assigned requirements and cannot be deleted",
        )
    db.delete(recruiter)
    db.commit()
    return None
