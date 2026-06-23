from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

# orthanc_dicom (default) | us_native_image
SOURCE_TYPE_ORTHANC = "orthanc_dicom"
SOURCE_TYPE_US_NATIVE = "us_native_image"


class Series(Base):
    __tablename__ = "series"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    series_instance_uid: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    study_id: Mapped[int] = mapped_column(ForeignKey("study.id"), nullable=False)
    series_description: Mapped[str | None] = mapped_column(String(512), nullable=True)
    modality: Mapped[str | None] = mapped_column(String(32), nullable=True)
    instance_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    source_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    native_image_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    image_width: Mapped[int | None] = mapped_column(Integer, nullable=True)
    image_height: Mapped[int | None] = mapped_column(Integer, nullable=True)

    study: Mapped["Study"] = relationship("Study", back_populates="series_list")
