from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class ResearchDataset(Base):
    __tablename__ = "research_dataset"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False)
    source: Mapped[str | None] = mapped_column(String(64), nullable=True)
    anonymization_policy: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    created_by_user_id: Mapped[int | None] = mapped_column(ForeignKey("research_user.id"), nullable=True)
    filter_criteria_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    members: Mapped[list["ResearchDatasetMember"]] = relationship(
        "ResearchDatasetMember", back_populates="dataset", cascade="all, delete-orphan"
    )