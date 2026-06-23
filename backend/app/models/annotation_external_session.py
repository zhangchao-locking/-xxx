"""Track LabelStudio / external annotation launch context (minimal task bridge)."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class AnnotationExternalSession(Base):
    __tablename__ = "annotation_external_session"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    external_system: Mapped[str] = mapped_column(String(32), default="labelstudio", nullable=False)
    study_instance_uid: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    series_instance_uid: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    annotation_set_id: Mapped[int | None] = mapped_column(
        ForeignKey("annotation_set.id"), nullable=True
    )
    annotation_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("annotation_version.id"), nullable=True
    )
    prelabel_version_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    imported_version_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_error: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    source_page: Mapped[str] = mapped_column(String(64), default="clinical_workbench", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="launched", nullable=False, index=True)
    launch_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    context_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    prelabel_payload_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("clinical_user.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )