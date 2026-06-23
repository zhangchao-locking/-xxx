import json
from datetime import datetime

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class QuantificationResult(Base):
    __tablename__ = "quantification_result"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    task_id: Mapped[int | None] = mapped_column(nullable=True, index=True)
    annotation_version_id: Mapped[int | None] = mapped_column(nullable=True, index=True)
    study_instance_uid: Mapped[str] = mapped_column(String(128), index=True)
    series_instance_uid: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    model_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    profile: Mapped[str | None] = mapped_column(String(64), nullable=True, default="ct_organ_v1")
    metrics_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    regions_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now())

    @property
    def metrics(self) -> dict:
        if not self.metrics_json:
            return {}
        try:
            return json.loads(self.metrics_json)
        except json.JSONDecodeError:
            return {}

    @property
    def regions(self) -> list:
        if not self.regions_json:
            return []
        try:
            data = json.loads(self.regions_json)
            return data if isinstance(data, list) else []
        except json.JSONDecodeError:
            return []
