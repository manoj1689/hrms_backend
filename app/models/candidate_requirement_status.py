from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import CandidateStatus


class CandidateRequirementStatus(Base):
    __tablename__ = "candidate_requirement_statuses"

    id: Mapped[int] = mapped_column(primary_key=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id"), index=True)
    requirement_id: Mapped[int] = mapped_column(ForeignKey("requirements.id"), index=True)
    status: Mapped[CandidateStatus] = mapped_column(default=CandidateStatus.pending)

    candidate = relationship("Candidate")
    requirement = relationship("Requirement")
