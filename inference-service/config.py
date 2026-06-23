from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(
            Path(__file__).resolve().parent / ".env",
            Path(__file__).resolve().parents[1] / ".env",
        ),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    service_port: int = 8000
    service_host: str = "0.0.0.0"

    orthanc_url: str = "http://127.0.0.1:8042"
    orthanc_username: str = "demo"
    orthanc_password: str = "demo"

    # mock | real | auto
    inference_mode: str = "mock"
    allow_fallback_to_mock: bool = True

    # cli (WSL2/Linux) | docker (optional)
    totals_segmentator_backend: str = "cli"
    totals_segmentator_cli: str = "TotalSegmentator"
    totals_segmentator_image: str = "wasserth/totalsegmentator:latest"
    totals_segmentator_mode: str = "fast"
    totals_segmentator_task: str = "total"
    totals_segmentator_timeout_sec: int = 600
    totals_segmentator_remote_url: str = ""

    work_dir: str = "/tmp/inference"
    results_public_dir: str = ""

    # Route A: export multi-label DICOM SEG to Orthanc for OHIF standard display
    export_dicom_seg: bool = True
    dicom_seg_max_segments: int = 12

    # P1: nnU-Net brain FLAIR weights directory (empty = Otsu PV path)
    mri_nnunet_model_dir: str = ""

    # TN3K thyroid US (example: D:\X\tn3k - 部署 - 副本 — set via env only)
    us_tn3k_root_dir: str = ""
    us_tn3k_nnunet_weights: str = ""
    us_tn3k_mkunet_weights: str = ""
    us_tn3k_yolo_weights: str = ""

    cors_allow_origins: str = "*"

    @property
    def cors_origins(self) -> list[str]:
        if self.cors_allow_origins == "*":
            return ["*"]
        return [o.strip() for o in self.cors_allow_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()