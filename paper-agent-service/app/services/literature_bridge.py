"""Literature prefetch for Camyla / auto-research jobs."""

from __future__ import annotations

from typing import Any

import httpx

from app.config import get_settings


def _summarize_hits(hits: list[dict]) -> str:
    if not hits:
        return "No literature hits prefetched."
    lines = []
    for i, h in enumerate(hits[:5], 1):
        title = h.get("title") or "Untitled"
        year = h.get("year") or "—"
        lines.append(f"{i}. {title} ({year})")
    return "Related work prefetch:\n" + "\n".join(lines)


def prefetch_literature(query: str, max_results: int = 8) -> dict[str, Any]:
    if not query.strip():
        return {"query": query, "hits": [], "source": "empty_query"}
    base = (get_settings().literature_service_url or "").strip().rstrip("/")
    if not base:
        return {
            "query": query,
            "hits": [],
            "source": "literature_service_unconfigured",
            "note": "Set LITERATURE_SERVICE_URL on paper-agent-service",
        }
    try:
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(
                f"{base}/v1/search",
                json={"query": query, "job_type": "search", "max_results": max_results},
            )
            resp.raise_for_status()
            data = resp.json()
            hits = data.get("hits") or []
            refs = []
            for h in hits[:max_results]:
                refs.append(
                    {
                        "title": h.get("title"),
                        "authors": h.get("authors"),
                        "year": h.get("year"),
                        "source": h.get("source"),
                        "doi": h.get("doi"),
                        "pmid": h.get("pmid"),
                        "url": h.get("url"),
                        "abstract": (h.get("abstract") or "")[:500],
                    }
                )
            return {
                "query": query,
                "hits": hits,
                "references": refs,
                "source": data.get("source") or "literature-service",
                "hit_count": len(hits),
                "related_work_summary": _summarize_hits(hits),
            }
    except Exception as exc:
        return {
            "query": query,
            "hits": [],
            "references": [],
            "source": "literature_prefetch_error",
            "error": str(exc)[:500],
        }
