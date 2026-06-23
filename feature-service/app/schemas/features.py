from pydantic import BaseModel, Field
from typing import Any


class ExtractRequest(BaseModel):
    study_instance_uid: str
    payload: dict[str, Any] = Field(default_factory=dict)
    options: dict[str, Any] = Field(default_factory=dict)


class FeatureSample(BaseModel):
    study_instance_uid: str
    features: dict[str, float | int | str | None]
    profile: str
    extractor: str


class ExtractResponse(BaseModel):
    schema: str = "medimg.research.features.v2"
    study_instance_uid: str
    profile: str
    extractor: str
    feature_names: list[str] = Field(default_factory=list)
    samples: list[FeatureSample] = Field(default_factory=list)
    feature_count: int = 0
    sample_count: int = 0
