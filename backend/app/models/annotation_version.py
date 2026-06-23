from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class AnnotationVersion(Base):
    __tablename__ = "annotation_version"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    annotation_set_id: Mapped[int] = mapped_column(ForeignKey("annotation_set.id"), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    payload_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    metrics_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("clinical_user.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    change_note: Mapped[str | None] = mapped_column(String(512), nullable=True)

    annotation_set: Mapped["AnnotationSet"] = relationship("AnnotationSet", back_populates="versions")