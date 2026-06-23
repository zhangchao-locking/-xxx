from pydantic import BaseModel, ConfigDict, Field


class PaperJobCreate(BaseModel):
    dataset_id: int
    dataset_code: str | None = None
    dataset_name: str | None = None
    sample_count: int = 0
    research_topic: str | None = None
    literature_query: str | None = None
    runner_type: str = "outline"


class CamylaJobCreate(BaseModel):
    dataset_id: int
    research_topic: str | None = None
    manifest: dict = Field(default_factory=dict)


class CamylaJobStatus(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    schema_version: str = Field(default="medimg.research.camyla.job.v1", alias="schema")
    job_id: str
    status: str
    progress: int = 0
    dataset_id: int | None = None
    runner_status: str = "skeleton"
    error: str | None = None


class CamylaResult(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    schema_version: str = Field(default="medimg.research.camyla.result.v1", alias="schema")
    job_id: str
    runner_status: str = "skeleton"
    proposal_summary: str = ""
    baseline_plan: str = ""
    experiment_stages: list = Field(default_factory=list)
    manuscript_outline: list = Field(default_factory=list)
    note: str | None = None


class PaperJobStatus(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    schema_version: str = Field(default="medimg.research.paper.job.v1", alias="schema")
    job_id: str
    status: str
    progress: int = 0
    dataset_id: int | None = None
    error: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    runner: str = "stub"


class PaperSection(BaseModel):
    key: str
    title: str
    content: str


class PaperResult(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    schema_version: str = Field(default="medimg.research.paper.result.v1", alias="schema")
    job_id: str
    status: str
    outline: list[str] = Field(default_factory=list)
    sections: list[PaperSection] = Field(default_factory=list)
    references: list[dict] = Field(default_factory=list)
    note: str | None = None
