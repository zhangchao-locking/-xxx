from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    service_port: int = 8011
    literature_service_url: str = "http://127.0.0.1:8010"
    backend_url: str = "http://127.0.0.1:8002"
    job_store_dir: str = "../data/paper-index/jobs"
    camyla_root: str = "../external/camyla"
    default_runner: str = "camyla"

    @property
    def job_store_root(self) -> Path:
        return Path(self.job_store_dir).resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()
