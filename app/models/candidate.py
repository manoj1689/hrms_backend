from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import JSON

from app.db.base import Base


class Candidate(Base):
    __tablename__ = "candidates"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    recruiter_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    first_name: Mapped[str | None] = mapped_column(String(120))
    last_name: Mapped[str | None] = mapped_column(String(120))
    email: Mapped[str | None] = mapped_column(String(255), index=True)
    phone: Mapped[str | None] = mapped_column(String(40), index=True)
    alt_phone: Mapped[str | None] = mapped_column(String(40))
    dob_day: Mapped[str | None] = mapped_column(String(2))
    dob_month: Mapped[str | None] = mapped_column(String(2))
    dob_year: Mapped[str | None] = mapped_column(String(4))
    gender: Mapped[str | None] = mapped_column(String(40))
    marital_status: Mapped[str | None] = mapped_column(String(40))
    interested_position: Mapped[str | None] = mapped_column(String(200))
    current_location: Mapped[str | None] = mapped_column(String(200))
    permanent_location: Mapped[str | None] = mapped_column(String(200))
    languages: Mapped[list[str] | None] = mapped_column(JSON, default=list)

    qualification: Mapped[str | None] = mapped_column(String(200))
    specialization: Mapped[str | None] = mapped_column(String(200))
    branch: Mapped[str | None] = mapped_column(String(200))
    college: Mapped[str | None] = mapped_column(String(200))
    university: Mapped[str | None] = mapped_column(String(200))
    year_passed: Mapped[str | None] = mapped_column(String(4))

    current_employer: Mapped[str | None] = mapped_column(String(200))
    current_designation: Mapped[str | None] = mapped_column(String(200))
    employment_type: Mapped[str | None] = mapped_column(String(80))
    total_exp_years: Mapped[int | None] = mapped_column()
    total_exp_months: Mapped[int | None] = mapped_column()
    current_ctc: Mapped[str | None] = mapped_column(String(40))
    expected_ctc: Mapped[str | None] = mapped_column(String(40))
    notice_period: Mapped[str | None] = mapped_column(String(80))

    skills: Mapped[list[str] | None] = mapped_column(JSON, default=list)
    certifications: Mapped[list[str] | None] = mapped_column(JSON, default=list)
    resume_url: Mapped[str | None] = mapped_column(Text)
    disabilities: Mapped[str | None] = mapped_column(String(80))

    tenant = relationship("Tenant")
    recruiter = relationship("User")

    @property
    def recruiter_name(self) -> str | None:
        if self.recruiter:
            return f"{self.recruiter.first_name or ''} {self.recruiter.last_name or ''}".strip() or None
        return None
