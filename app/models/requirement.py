from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import JSON

from app.db.base import Base
from app.models.enums import RequirementPriority, RequirementStatus


class Requirement(Base):
    __tablename__ = "requirements"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("companies.id"), index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    skills: Mapped[list[str] | None] = mapped_column(JSON, default=list)
    min_exp: Mapped[int | None] = mapped_column()
    max_exp: Mapped[int | None] = mapped_column()
    positions: Mapped[int | None] = mapped_column()
    filled: Mapped[int | None] = mapped_column()
    requirement_date: Mapped[str | None] = mapped_column(String(20))
    validity_days: Mapped[int | None] = mapped_column()
    status: Mapped[RequirementStatus] = mapped_column(default=RequirementStatus.pending)
    priority: Mapped[RequirementPriority] = mapped_column(default=RequirementPriority.normal)
    recruiter_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))

    company = relationship("Company")
    tenant = relationship("Tenant")
    recruiter = relationship("User")

    @property
    def company_name(self) -> str | None:
        if self.company:
            return self.company.name
        return None
