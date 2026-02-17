from sqlalchemy import ForeignKey, String, Integer, JSON, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.enums import BulkUploadStatus


class BulkUploadJob(Base):
    __tablename__ = "bulk_upload_jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    tenant_id: Mapped[int] = mapped_column(ForeignKey("tenants.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    status: Mapped[BulkUploadStatus] = mapped_column(default=BulkUploadStatus.processing)
    total_files: Mapped[int] = mapped_column(Integer, default=0)
    processed: Mapped[int] = mapped_column(Integer, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, default=0)
    file_names: Mapped[list | None] = mapped_column(JSON, default=list)
    results: Mapped[list | None] = mapped_column(JSON, default=list)
    total_cost_usd: Mapped[str | None] = mapped_column(String(20), default="0")
    created_at: Mapped[str | None] = mapped_column(String(40))

    tenant = relationship("Tenant")
    user = relationship("User")
