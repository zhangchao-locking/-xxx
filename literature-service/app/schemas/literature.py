from pydantic import BaseModel, Field


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)
    job_type: str = "search"
    max_results: int = Field(default=20, ge=1, le=50)
    include_local: bool = True


class IndexLocalRequest(BaseModel):
    file_path: str | None = None
    title: str | None = None
    authors: list[str] | None = None
    doi: str | None = None
    pmid: str | None = None


class LiteratureHit(BaseModel):
    title: str
    authors: list[str] = Field(default_factory=list)
    year: int | None = None
    source: str
    abstract: str | None = None
    doi: str | None = None
    pmid: str | None = None
    openalex_id: str | None = None
    url: str | None = None
    is_open_access: bool = False
    fulltext_available: bool = False
    local_indexed: bool = False
    document_id: str | None = None
    snippets: list[str] = Field(default_factory=list)


class SearchResponse(BaseModel):
    schema: str = "medimg.research.literature.v2"
    query: str
    hits: list[LiteratureHit] = Field(default_factory=list)
    source: str = "literature-service"
    note: str | None = None


class IndexedDocument(BaseModel):
    document_id: str
    title: str
    authors: list[str] = Field(default_factory=list)
    year: int | None = None
    doi: str | None = None
    pmid: str | None = None
    file_name: str
    indexed_at: str
    char_count: int = 0


class DocumentsResponse(BaseModel):
    schema: str = "medimg.research.literature.documents.v1"
    documents: list[IndexedDocument] = Field(default_factory=list)
    total: int = 0


class QARequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    max_sources: int = Field(default=5, ge=1, le=20)


class QASource(BaseModel):
    title: str
    document_id: str | None = None
    pmid: str | None = None
    doi: str | None = None
    source: str
    snippet: str | None = None


class QAResponse(BaseModel):
    schema: str = "medimg.research.literature.qa.v1"
    question: str
    answer: str
    sources: list[QASource] = Field(default_factory=list)
    source_count: int = 0
