"""Camyla auto-research result schemas."""

from pydantic import BaseModel, ConfigDict, Field


class AutoResearchJobCreate(BaseModel):
    dataset_id: int
    research_topic: str | None = None
    literature_query: str | None = None
    include_literature: bool = True
    camyla_mode: str = "debug_baseline"
    manifest: dict = Field(default_factory=dict)
    task_type: str = "auto_research"
    runner_type: str = "camyla"
    platform_job_id: str | None = None


class AutoResearchJobStatus(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    schema_version: str = Field(default="medimg.research.auto_research.job.v1", alias="schema")
    job_id: str
    status: str
    progress: int = 0
    dataset_id: int | None = None
    task_type: str = "auto_research"
    runner_status: str = "pending"
    error: str | None = None
    platform_job_id: str | None = None


class AutoResearchResult(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    schema_version: str = Field(default="medimg.research.camyla.result.v2", alias="schema")
    job_id: str
    runner_status: str = "skeleton"
    task_type: str = "auto_research"
    plan: dict = Field(default_factory=dict)
    run_summary: dict = Field(default_factory=dict)
    artifacts: list = Field(default_factory=list)
    paper_draft: dict = Field(default_factory=dict)
    references: list = Field(default_factory=list)
    related_work_summary: str = ""
    errors: list = Field(default_factory=list)
    logs_tail: str = ""
    # legacy fields for UI compatibility
    proposal_summary: str = ""
    baseline_plan: str = ""
    experiment_stages: list = Field(default_factory=list)
    manuscript_outline: list = Field(default_factory=list)
    note: str | None = None
