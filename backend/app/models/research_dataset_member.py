from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class ResearchDatasetMember(Base):
    __tablename__ = "research_dataset_member"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    dataset_id: Mapped[int] = mapped_column(ForeignKey("research_dataset.id"), index=True, nullable=False)
    study_instance_uid: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    patient_id_snapshot: Mapped[str | None] = mapped_column(String(128), nullable=True)
    annotation_version_ids_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_result_ids_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    report_id: Mapped[int | None] = mapped_column(nullable=True)
    anonymized_payload_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    provenance_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    dataset: Mapped["ResearchDataset"] = relationship("ResearchDataset", back_populates="members")