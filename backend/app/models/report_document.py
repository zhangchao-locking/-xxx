from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class ReportDocument(Base):
    __tablename__ = "report_document"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    study_instance_uid: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    template_id: Mapped[int | None] = mapped_column(ForeignKey("report_template.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    title: Mapped[str | None] = mapped_column(String(512), nullable=True)
    structured_input_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_html: Mapped[str | None] = mapped_column(Text, nullable=True)
    annotation_version_ids_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_result_ids_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("clinical_user.id"), nullable=True)
    reviewed_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("clinical_user.id"), nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    patient_sync_status: Mapped[str] = mapped_column(String(32), default="not_synced", nullable=False)
    pdf_storage_uri: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )