from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Study(Base):
    __tablename__ = "study"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    study_instance_uid: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patient.id"), nullable=False)
    accession_number: Mapped[str | None] = mapped_column(String(128), nullable=True)
    study_date: Mapped[str | None] = mapped_column(String(32), nullable=True)
    study_description: Mapped[str | None] = mapped_column(String(512), nullable=True)
    modalities: Mapped[str | None] = mapped_column(String(128), nullable=True)

    patient: Mapped["Patient"] = relationship("Patient", back_populates="studies")
    series_list: Mapped[list["Series"]] = relationship("Series", back_populates="study")