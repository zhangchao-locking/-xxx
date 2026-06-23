import json
from pathlib import Path

from app.core.config import get_settings


def storage_root() -> Path:
    """Repo-root `storage/` (same path used for save_json and GET /artifacts)."""
    root = Path(__file__).resolve().parents[3] / "storage"
    root.mkdir(parents=True, exist_ok=True)
    return root


def _root() -> Path:
    return storage_root()


def save_json(relative_path: str, data: dict) -> str:
    path = _root() / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return str(path)


def save_bytes(relative_path: str, content: bytes) -> str:
    path = _root() / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return str(path)


def public_uri(relative_path: str) -> str:
    api = get_settings().api_public_url.rstrip("/")
    return f"{api}/api/clinical/artifacts/{relative_path.replace(chr(92), '/')}"