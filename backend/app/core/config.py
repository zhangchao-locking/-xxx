from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(
            Path(__file__).resolve().parents[3] / ".env",
            Path(__file__).resolve().parents[2] / ".env",
        ),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    postgres_port: int = 5433
    orthanc_http_port: int = 8042
    ohif_port: int = 3003
    backend_port: int = 8002
    frontend_port: int = 3000

    orthanc_username: str = "demo"
    orthanc_password: str = "demo"
    orthanc_url: str = "http://127.0.0.1:8042"

    database_url: str = "postgresql+psycopg://postgres:postgres@127.0.0.1:5433/medimg"
    ohif_viewer_base_url: str = "http://127.0.0.1:3003"
    api_public_url: str = "http://127.0.0.1:8002"
    cors_allow_origins: str = (
        "http://127.0.0.1:3000,http://localhost:3000,"
        "http://127.0.0.1:3003,http://localhost:3003"
    )

    clinical_auth_required: bool = False

    segmentation_service_url: str = ""
    segmentation_service_timeout_sec: float = 300.0
    segmentation_fallback_stub: bool = True

    report_llm_url: str = ""
    report_llm_api_key: str = ""
    report_llm_timeout_sec: float = 120.0
    report_fallback_rules: bool = True
    llm_provider: str = ""
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = "qwen-plus"

    auth_mode: str = "dev_headers"
    jwt_secret_key: str = "change-me-in-production-use-long-random-secret"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 480

    patient_auth_required: bool = False
    research_auth_required: bool = False

    patient_sync_worker_enabled: bool = True
    patient_sync_worker_interval_sec: float = 15.0
    patient_portal_webhook_url: str = ""

    feature_extraction_service_url: str = ""
    feature_extraction_fallback_stub: bool = True

    label_studio_url: str = ""
    label_studio_api_token: str = ""
    label_studio_project_id: str = ""
    label_studio_task_api_path: str = "/api/tasks"
    label_studio_webhook_secret: str = ""

    literature_service_url: str = ""
    paper_generation_service_url: str = ""
    paper_library_dir: str = ""
    paper_search_enabled: bool = True
    paper_agent_enabled: bool = True

    # US native 2D samples (JPG/PNG — not Orthanc)
    us_native_samples_dir: str = ""

    @property
    def paper_library_root(self) -> Path:
        if self.paper_library_dir.strip():
            return Path(self.paper_library_dir).resolve()
        return (Path(__file__).resolve().parents[3] / "data" / "papers").resolve()

    @property
    def us_native_samples_root(self) -> Path:
        if self.us_native_samples_dir.strip():
            return Path(self.us_native_samples_dir).resolve()
        return (Path(__file__).resolve().parents[3] / "data" / "us-native-samples").resolve()

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_allow_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()