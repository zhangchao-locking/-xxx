from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    service_port: int = 8010
    paper_library_dir: str = "../data/papers"
    paper_index_dir: str = "../data/paper-index"
    qdrant_url: str = ""
    grobid_url: str = ""
    search_timeout_sec: float = 30.0
    max_online_results: int = 15

    @property
    def library_root(self) -> Path:
        return Path(self.paper_library_dir).resolve()

    @property
    def index_root(self) -> Path:
        return Path(self.paper_index_dir).resolve()

    @property
    def manifest_path(self) -> Path:
        return self.index_root / "manifest.json"


@lru_cache
def get_settings() -> Settings:
    return Settings()
