from pydantic import BaseModel


class StudyWorklistItem(BaseModel):
    id: int
    study_instance_uid: str
    patient_db_id: int
    patient_id: str
    patient_name: str | None = None
    sex: str | None = None
    birth_date: str | None = None
    accession_number: str | None = None
    study_date: str | None = None
    study_description: str | None = None
    modalities: str | None = None

    # Aggregated for clinical worklist (Orthanc-synced DB + platform)
    exam_time: str | None = None
    patient_sex_display: str | None = None
    age_display: str | None = None
    primary_modality: str | None = None
    series_count: int = 0
    ai_status: str = "未发起"
    report_status: str = "无报告"
    archive_status: str = "未同步"
    has_seg: bool = False
    has_annotation: bool = False
    latest_model_type: str | None = None
    check_status: str = "已登记"


class SeriesItem(BaseModel):
    id: int
    series_instance_uid: str
    series_description: str | None = None
    modality: str | None = None
    instance_count: int
    source_type: str | None = None
    image_url: str | None = None
    image_width: int | None = None
    image_height: int | None = None


class UsNativeStudyOut(BaseModel):
    study_instance_uid: str
    series_instance_uid: str
    modality: str = "US"
    source_type: str = "us_native_image"
    image_url: str
    image_width: int | None = None
    image_height: int | None = None
    study_description: str | None = None
    series_description: str | None = None
    patient_id: str | None = None
    patient_name: str | None = None