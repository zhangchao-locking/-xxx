"""Local PDF library: ingest, text extraction, keyword search."""

from __future__ import annotations

import json
import logging
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.schemas.literature import IndexedDocument, LiteratureHit
from app.services.metadata_search import _snippet_from_text

logger = logging.getLogger(__name__)


def _ensure_dirs() -> None:
    settings = get_settings()
    settings.library_root.mkdir(parents=True, exist_ok=True)
    settings.index_root.mkdir(parents=True, exist_ok=True)


def _load_manifest() -> dict[str, Any]:
    _ensure_dirs()
    path = get_settings().manifest_path
    if not path.exists():
        return {"documents": []}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {"documents": []}


def _save_manifest(data: dict[str, Any]) -> None:
    _ensure_dirs()
    path = get_settings().manifest_path
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _extract_pdf_text(file_path: Path) -> str:
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(file_path))
        parts: list[str] = []
        for page in reader.pages[:50]:
            text = page.extract_text()
            if text:
                parts.append(text)
        return "\n".join(parts)
    except Exception as exc:
        logger.warning("PDF text extraction failed for %s: %s", file_path, exc)
        return ""


def _guess_title_from_text(text: str, fallback: str) -> str:
    for line in text.splitlines()[:30]:
        line = line.strip()
        if 10 <= len(line) <= 300:
            return line
    return fallback


def index_local_file(
    source_path: Path,
    *,
    title: str | None = None,
    authors: list[str] | None = None,
    doi: str | None = None,
    pmid: str | None = None,
    copy_into_library: bool = True,
) -> IndexedDocument:
    _ensure_dirs()
    settings = get_settings()
    if not source_path.exists():
        raise FileNotFoundError(f"File not found: {source_path}")

    doc_id = uuid.uuid4().hex[:16]
    dest_name = f"{doc_id}_{source_path.name}"
    dest_path = settings.library_root / dest_name
    if copy_into_library:
        if source_path.resolve() != dest_path.resolve():
            dest_path.write_bytes(source_path.read_bytes())
        work_path = dest_path
    else:
        work_path = source_path

    full_text = _extract_pdf_text(work_path) if work_path.suffix.lower() == ".pdf" else work_path.read_text(
        encoding="utf-8", errors="ignore"
    )
    resolved_title = title or _guess_title_from_text(full_text, source_path.stem)
    now = datetime.now(timezone.utc).isoformat()
    entry = {
        "document_id": doc_id,
        "title": resolved_title,
        "authors": authors or [],
        "year": None,
        "doi": doi,
        "pmid": pmid,
        "file_name": dest_name if copy_into_library else source_path.name,
        "file_path": str(work_path),
        "indexed_at": now,
        "char_count": len(full_text),
        "full_text": full_text[:500_000],
    }
    manifest = _load_manifest()
    manifest["documents"].append(entry)
    _save_manifest(manifest)
    return IndexedDocument(
        document_id=doc_id,
        title=resolved_title,
        authors=authors or [],
        year=None,
        doi=doi,
        pmid=pmid,
        file_name=entry["file_name"],
        indexed_at=now,
        char_count=len(full_text),
    )


def list_documents() -> list[IndexedDocument]:
    manifest = _load_manifest()
    docs: list[IndexedDocument] = []
    for row in manifest.get("documents", []):
        docs.append(
            IndexedDocument(
                document_id=row["document_id"],
                title=row.get("title", ""),
                authors=row.get("authors") or [],
                year=row.get("year"),
                doi=row.get("doi"),
                pmid=row.get("pmid"),
                file_name=row.get("file_name", ""),
                indexed_at=row.get("indexed_at", ""),
                char_count=row.get("char_count", 0),
            )
        )
    return docs


def search_local(query: str, max_results: int = 10) -> list[LiteratureHit]:
    manifest = _load_manifest()
    terms = [t for t in re.split(r"\s+", query.lower()) if len(t) > 2]
    hits: list[tuple[int, LiteratureHit]] = []

    for row in manifest.get("documents", []):
        text = (row.get("full_text") or "").lower()
        title = row.get("title") or "Untitled"
        score = 0
        for term in terms:
            score += text.count(term) * 2
            if term in title.lower():
                score += 5
        if not terms or score > 0:
            full_text = row.get("full_text") or ""
            snippet = _snippet_from_text(full_text or title, query) if full_text else title
            hits.append(
                (
                    score,
                    LiteratureHit(
                        title=title,
                        authors=row.get("authors") or [],
                        year=row.get("year"),
                        source="local_library",
                        abstract=(full_text[:600] + "…") if len(full_text) > 600 else full_text or None,
                        doi=row.get("doi"),
                        pmid=row.get("pmid"),
                        is_open_access=True,
                        fulltext_available=True,
                        local_indexed=True,
                        document_id=row.get("document_id"),
                        snippets=[snippet] if snippet else [],
                    ),
                )
            )

    hits.sort(key=lambda x: x[0], reverse=True)
    return [h for _, h in hits[:max_results]]
