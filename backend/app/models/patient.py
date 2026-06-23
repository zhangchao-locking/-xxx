from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Patient(Base):
    __tablename__ = "patient"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    patient_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    sex: Mapped[str | None] = mapped_column(String(16), nullable=True)
    birth_date: Mapped[str | None] = mapped_column(String(32), nullable=True)

    studies: Mapped[list["Study"]] = relationship("Study", back_populates="patient")