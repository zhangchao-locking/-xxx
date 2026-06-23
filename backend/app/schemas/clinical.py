from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

AnnotationSource = Literal["manual", "ai", "ai_corrected", "imported"]
AnnotationStatus = Literal["draft", "active", "superseded", "archived"]
ReportStatus = Literal["draft", "pending_review", "approved", "archived", "rejected"]
TaskStatus = Literal["pending", "running", "completed", "failed", "cancelled"]


class AnnotationSetCreate(BaseModel):
    study_instance_uid: str
    series_instance_uid: str | None = None
    name: str | None = None
    created_by_user_id: int | None = None


class AnnotationSetOut(BaseModel):
    id: int
    study_instance_uid: str
    series_instance_uid: str | None
    name: str | None
    status: str
    created_by_user_id: int | None
    created_at: datetime | None
    updated_at: datetime | None
    latest_version_number: int | None = None

    model_config = {"from_attributes": True}


class AnnotationVersionCreate(BaseModel):
    payload: dict[str, Any] = Field(default_factory=dict)
    source: AnnotationSource = "manual"
    status: AnnotationStatus = "draft"
    metrics: dict[str, Any] | None = None
    change_note: str | None = None
    created_by_user_id: int | None = None


class AnnotationVersionUpdate(BaseModel):
    payload: dict[str, Any] | None = None
    status: AnnotationStatus | None = None
    metrics: dict[str, Any] | None = None
    change_note: str | None = None
    source: AnnotationSource | None = None


class AnnotationVersionOut(BaseModel):
    id: int
    annotation_set_id: int
    version_number: int
    source: str
    status: str
    payload: dict[str, Any]
    metrics: dict[str, Any] | None
    created_by_user_id: int | None
    created_at: datetime | None
    change_note: str | None

    model_config = {"from_attributes": True}


class AnnotationExternalLaunchRequest(BaseModel):
    study_instance_uid: str
    series_instance_uid: str | None = None
    annotation_set_id: int | None = None
    annotation_version_id: int | None = None
    source_page: str = "clinical_workbench"


class PrelabelSummary(BaseModel):
    available: bool = False
    version_id: int | None = None
    source: str | None = None
    kind: Literal["ai", "manual", "none"] = "none"
    version_number: int | None = None
    summary: dict[str, Any] | None = None
    payload: dict[str, Any] | None = None


class LabelStudioTaskInfo(BaseModel):
    task_payload_prepared: bool = False
    task_created: bool = False
    launch_mode: Literal["api", "degraded"] = "degraded"
    external_task_id: str | None = None
    external_project_id: str | None = None
    task_error: str | None = None


class AnnotationExternalLaunchResponse(BaseModel):
    session_id: int
    status: str
    launch_url: str | None
    label_studio_configured: bool
    has_prelabel: bool = False
    prelabel_available: bool = False
    prelabel_version_id: int | None = None
    prelabel_source: str | None = None
    prelabel_kind: Literal["ai", "manual", "none"] = "none"
    prelabel_summary: dict[str, Any] | None = None
    prelabel_payload: dict[str, Any] | None = None
    prelabel: PrelabelSummary | None = None
    labelstudio_task: LabelStudioTaskInfo | None = None
    external_system: str = "labelstudio"


class AnnotationExternalImportRequest(BaseModel):
    session_id: int
    payload: dict[str, Any] = Field(default_factory=dict)
    annotation_set_id: int | None = None
    source: AnnotationSource = "imported"
    change_note: str | None = None
    external_task_id: str | None = None
    external_project_id: str | None = None
    via: str | None = None


class AnnotationExternalImportResponse(BaseModel):
    session_id: int
    status: str
    annotation_set_id: int
    annotation_version_id: int
    version_number: int
    source: str


class LabelStudioWebhookRequest(BaseModel):
    """Convention until real LS webhook sample: session_id or medimg_session required."""

    session_id: int | None = None
    medimg_session: int | None = None
    payload: dict[str, Any] | None = None
    annotation: dict[str, Any] | None = None
    result: dict[str, Any] | None = None
    task: dict[str, Any] | None = None
    external_task_id: str | None = None
    external_project_id: str | None = None


class AnnotationExternalSessionSummary(BaseModel):
    session_id: int
    status: str
    prelabel_version_id: int | None = None
    imported_version_id: int | None = None
    prelabel_available: bool = False
    prelabel_kind: Literal["ai", "manual", "none"] = "none"
    task_payload_prepared: bool = False
    task_created: bool = False
    launch_mode: Literal["api", "degraded"] = "degraded"
    external_task_id: str | None = None
    external_project_id: str | None = None
    webhook_received_count: int = 0
    last_webhook_at: str | None = None
    error_message: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class SegmentationJobCreate(BaseModel):
    study_instance_uid: str
    series_instance_uid: str | None = None
    model_type: str = "default_organ"
    options: dict[str, Any] | None = None


class TaskOut(BaseModel):
    id: int
    task_type: str | None
    status: str | None
    study_instance_uid: str | None
    series_instance_uid: str | None
    model_type: str | None
    progress: int | None
    error_message: str | None
    error_kind: str | None = None
    user_message: str | None = None
    result: dict[str, Any] | None
    created_at: datetime | None
    updated_at: datetime | None
    completed_at: datetime | None

    model_config = {"from_attributes": True}


class SegmentationResultOut(BaseModel):
    task_id: int
    study_instance_uid: str
    series_instance_uid: str | None
    model_type: str | None
    mask_storage_uri: str | None
    overlay: dict[str, Any] | None
    metrics: dict[str, Any] | None
    annotation_version_id: int | None


class QuantificationOut(BaseModel):
    id: int
    task_id: int | None
    annotation_version_id: int | None
    study_instance_uid: str
    series_instance_uid: str | None
    model_type: str | None
    profile: str | None
    metrics: dict[str, Any]
    regions: list[dict[str, Any]]
    created_at: datetime | None

    model_config = {"from_attributes": True}


class ReportGenerateRequest(BaseModel):
    study_instance_uid: str
    template_code: str | None = "generic_imaging"
    annotation_version_ids: list[int] | None = None
    ai_result_ids: list[int] | None = None
    extra_context: dict[str, Any] | None = None
    created_by_user_id: int | None = None


class ReportUpdateRequest(BaseModel):
    title: str | None = None
    content_html: str | None = None
    content: dict[str, Any] | None = None
    status: ReportStatus | None = None


class ReportReviewRequest(BaseModel):
    action: Literal["submit", "approve", "reject", "archive"]
    reviewer_user_id: int | None = None
    comment: str | None = None


class SegmentationAlgorithmOut(BaseModel):
    model_type: str
    modality: str = "CT"
    engine: str = ""
    adapter: str = ""
    enabled: bool = True
    description: str = ""


class SegmentationAlgorithmsResponse(BaseModel):
    source: str
    algorithms: list[SegmentationAlgorithmOut]


class ReportRegenerationHintOut(BaseModel):
    should_regenerate: bool = False
    reason: str = ""
    message: str | None = None
    recommended_annotation_version_ids: list[int] = Field(default_factory=list)
    used_annotation_version_ids: list[int] = Field(default_factory=list)


class ReportAnnotationRecommendOut(BaseModel):
    recommended_annotation_version_ids: list[int]
    selection_mode: str
    priority_rule: str
    annotation_sources: list[str] = Field(default_factory=list)
    primary_annotation_source: str | None = None
    is_revision_based: bool = False
    has_imported_annotation: bool = False
    has_ai_corrected_annotation: bool = False
    has_manual_annotation: bool = False
    has_ai_annotation: bool = False
    annotation_versions: list[dict[str, Any]] = Field(default_factory=list)


class ReportDocumentOut(BaseModel):
    id: int
    study_instance_uid: str
    template_id: int | None
    status: str
    version_number: int
    title: str | None
    structured_input: dict[str, Any] | None
    content: dict[str, Any] | None
    content_html: str | None
    annotation_version_ids: list[int]
    ai_result_ids: list[int]
    annotation_sources: list[str] = Field(default_factory=list)
    primary_annotation_source: str | None = None
    is_revision_based: bool = False
    annotation_selection_mode: str | None = None
    report_generation_mode: str | None = None
    llm_provider: str | None = None
    llm_model: str | None = None
    patient_sync_status: str
    pdf_storage_uri: str | None
    created_at: datetime | None
    updated_at: datetime | None
    archived_at: datetime | None

    model_config = {"from_attributes": True}