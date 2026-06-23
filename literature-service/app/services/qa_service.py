"""Citation-backed Q&A from local index + metadata snippets only."""

from __future__ import annotations

from app.schemas.literature import QAResponse, QASource
from app.services.local_index import search_local
from app.services.metadata_search import search_online_metadata


async def answer_question(question: str, max_sources: int = 5) -> QAResponse:
    local_hits = search_local(question, max_results=max_sources)
    online_hits = await search_online_metadata(question, max_results=max(3, max_sources))

    sources: list[QASource] = []
    snippets: list[str] = []

    for hit in local_hits[:max_sources]:
        sources.append(
            QASource(
                title=hit.title,
                document_id=hit.document_id,
                pmid=hit.pmid,
                doi=hit.doi,
                source=hit.source,
                snippet=(hit.snippets[0] if hit.snippets else hit.abstract),
            )
        )
        if hit.snippets:
            snippets.extend(hit.snippets[:2])
        elif hit.abstract:
            snippets.append(hit.abstract[:400])

    for hit in online_hits:
        if len(sources) >= max_sources:
            break
        if hit.doi and any(s.doi == hit.doi for s in sources):
            continue
        if hit.pmid and any(s.pmid == hit.pmid for s in sources):
            continue
        sources.append(
            QASource(
                title=hit.title,
                document_id=hit.document_id,
                pmid=hit.pmid,
                doi=hit.doi,
                source=hit.source,
                snippet=(hit.snippets[0] if hit.snippets else (hit.abstract or "")[:400]),
            )
        )
        if hit.abstract:
            snippets.append(hit.abstract[:400])

    if snippets:
        answer = (
            f"Based on {len(sources)} indexed source(s), relevant excerpts suggest: "
            + " ".join(snippets[:3])[:1200]
        )
    else:
        answer = (
            "No indexed local PDF or metadata snippets matched this question. "
            "Upload PDFs to the local library or refine your query."
        )

    return QAResponse(
        question=question,
        answer=answer,
        sources=sources,
        source_count=len(sources),
    )
