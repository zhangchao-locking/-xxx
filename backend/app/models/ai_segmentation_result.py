from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class AiSegmentationResult(Base):
    __tablename__ = "ai_segmentation_result"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("task.id"), unique=True, nullable=False, index=True)
    study_instance_uid: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    series_instance_uid: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    model_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    mask_storage_uri: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    overlay_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    metrics_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    annotation_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("annotation_version.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())