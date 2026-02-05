from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.deps import get_db
from app.models.company import Company
from app.models.enums import UserRole
from app.models.requirement import Requirement
from app.models.user import User
from app.schemas.company import CompanyCreate, CompanyOut, CompanyUpdate

router = APIRouter()


@router.get("/", response_model=list[CompanyOut])
def list_companies(
    q: str | None = None,
    name: str | None = None,
    email: str | None = None,
    phone: str | None = None,
    city: str | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Company)
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        query = query.filter(Company.tenant_id == current_user.tenant_id)

    if name:
        query = query.filter(Company.name.ilike(f"%{name.strip()}%"))
    if email:
        query = query.filter(Company.email.ilike(f"%{email.strip()}%"))
    if phone:
        query = query.filter(Company.phone.ilike(f"%{phone.strip()}%"))
    if city:
        query = query.filter(Company.city.ilike(f"%{city.strip()}%"))

    if q:
        term = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Company.name.ilike(term),
                Company.email.ilike(term),
                Company.phone.ilike(term),
                Company.city.ilike(term),
            )
        )
    return query.all()


@router.post("/", response_model=CompanyOut)
def create_company(
    payload: CompanyCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    data = payload.model_dump()
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        data["tenant_id"] = current_user.tenant_id
    company = Company(**data)
    db.add(company)
    db.commit()
    db.refresh(company)
    return company


@router.get("/{company_id}", response_model=CompanyOut)
def get_company(
    company_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    company = db.query(Company).get(company_id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        if company.tenant_id != current_user.tenant_id:
            raise HTTPException(status_code=404, detail="Company not found")
    return company


@router.put("/{company_id}", response_model=CompanyOut)
def update_company(
    company_id: int,
    payload: CompanyUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    company = db.query(Company).get(company_id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        if company.tenant_id != current_user.tenant_id:
            raise HTTPException(status_code=404, detail="Company not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(company, key, value)
    db.commit()
    db.refresh(company)
    return company


@router.delete("/{company_id}", status_code=204)
def delete_company(
    company_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    company = db.query(Company).get(company_id)
    if not company:
        raise HTTPException(status_code=404, detail="Company not found")
    if current_user.role != UserRole.super_admin and current_user.tenant_id:
        if company.tenant_id != current_user.tenant_id:
            raise HTTPException(status_code=404, detail="Company not found")
    has_requirements = (
        db.query(Requirement.id).filter(Requirement.company_id == company_id).first() is not None
    )
    if has_requirements:
        raise HTTPException(
            status_code=409,
            detail="Company has requirements and cannot be deleted",
        )
    db.delete(company)
    db.commit()
    return None
