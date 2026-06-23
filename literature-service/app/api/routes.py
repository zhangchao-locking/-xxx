from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.schemas.literature import (
    DocumentsResponse,
    IndexLocalRequest,
    QARequest,
    QAResponse,
    SearchRequest,
    SearchResponse,
)
from app.services.local_index import index_local_file, list_documents, search_local
from app.services.metadata_search import search_online_metadata
from app.services.qa_service import answer_question

router = APIRouter(prefix="/v1", tags=["literature"])


@router.get("/health")
def health():
    return {"status": "ok", "service": "literature-service"}


@router.post("/search", response_model=SearchResponse)
async def search(body: SearchRequest):
    online = await search_online_metadata(body.query, body.max_results)
    local_hits = search_local(body.query, max_results=10) if body.include_local else []

    # Mark online hits that exist in local library
    local_dois = {h.doi for h in local_hits if h.doi}
    local_pmids = {h.pmid for h in local_hits if h.pmid}
    for hit in online:
        if hit.doi and hit.doi in local_dois:
            hit.local_indexed = True
            hit.fulltext_available = True
        if hit.pmid and hit.pmid in local_pmids:
            hit.local_indexed = True
            hit.fulltext_available = True

    merged = online + [h for h in local_hits if h.document_id not in {x.document_id for x in online}]
    return SearchResponse(query=body.query, hits=merged[: body.max_results])


@router.post("/index/local")
async def index_local_json(body: IndexLocalRequest):
    if not body.file_path:
        raise HTTPException(400, "file_path required for JSON index request")
    from pathlib import Path

    try:
        doc = index_local_file(
            Path(body.file_path),
            title=body.title,
            authors=body.authors,
            doi=body.doi,
            pmid=body.pmid,
            copy_into_library=True,
        )
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(500, f"index failed: {exc}") from exc
    return {"schema": "medimg.research.literature.index.v1", "document": doc}


@router.post("/index/local/upload")
async def index_local_upload(
    file: UploadFile = File(...),
    title: str | None = Form(None),
    doi: str | None = Form(None),
    pmid: str | None = Form(None),
):
    import tempfile
    from pathlib import Path

    suffix = Path(file.filename or "upload.pdf").suffix or ".pdf"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = Path(tmp.name)
    try:
        doc = index_local_file(tmp_path, title=title, doi=doi, pmid=pmid, copy_into_library=True)
    finally:
        tmp_path.unlink(missing_ok=True)
    return {"schema": "medimg.research.literature.index.v1", "document": doc}


@router.get("/documents", response_model=DocumentsResponse)
def documents():
    docs = list_documents()
    return DocumentsResponse(documents=docs, total=len(docs))


@router.post("/qa", response_model=QAResponse)
async def qa(body: QARequest):
    return await answer_question(body.question, body.max_sources)
