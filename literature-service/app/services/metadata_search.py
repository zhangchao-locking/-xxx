"""Online metadata search via open APIs (PubMed, Europe PMC, OpenAlex, Crossref)."""

from __future__ import annotations

import logging
import re
import xml.etree.ElementTree as ET
from typing import Any

import httpx

from app.config import get_settings
from app.schemas.literature import LiteratureHit

logger = logging.getLogger(__name__)


def _norm_doi(doi: str | None) -> str | None:
    if not doi:
        return None
    d = doi.strip().lower()
    if d.startswith("https://doi.org/"):
        d = d[16:]
    return d or None


def _dedupe_key(hit: LiteratureHit) -> str:
    if hit.pmid:
        return f"pmid:{hit.pmid}"
    if hit.doi:
        return f"doi:{_norm_doi(hit.doi)}"
    if hit.openalex_id:
        return f"oa:{hit.openalex_id}"
    return f"title:{hit.title.lower()[:120]}"


def _merge_hits(hits: list[LiteratureHit]) -> list[LiteratureHit]:
    seen: dict[str, LiteratureHit] = {}
    for h in hits:
        key = _dedupe_key(h)
        if key not in seen:
            seen[key] = h
            continue
        existing = seen[key]
        if not existing.abstract and h.abstract:
            existing.abstract = h.abstract
        if not existing.doi and h.doi:
            existing.doi = h.doi
        if not existing.pmid and h.pmid:
            existing.pmid = h.pmid
        if not existing.url and h.url:
            existing.url = h.url
        if h.is_open_access:
            existing.is_open_access = True
        if h.fulltext_available:
            existing.fulltext_available = True
        for s in h.snippets:
            if s not in existing.snippets:
                existing.snippets.append(s)
    return list(seen.values())


async def search_europe_pmc(query: str, max_results: int) -> list[LiteratureHit]:
    url = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
    params = {"query": query, "format": "json", "pageSize": max_results, "resultType": "core"}
    hits: list[LiteratureHit] = []
    try:
        async with httpx.AsyncClient(timeout=get_settings().search_timeout_sec) as client:
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            data = resp.json()
        for row in data.get("resultList", {}).get("result", []) or []:
            pmid = str(row.get("pmid")) if row.get("pmid") else None
            doi = row.get("doi")
            is_oa = bool(row.get("isOpenAccess") == "Y")
            fulltext = is_oa or bool(row.get("hasPDF") == "Y")
            abstract = row.get("abstractText") or None
            snippets: list[str] = []
            if abstract:
                snippets.append(_snippet_from_text(abstract, query))
            hits.append(
                LiteratureHit(
                    title=row.get("title") or "Untitled",
                    authors=_parse_author_list(row.get("authorString")),
                    year=_parse_year(row.get("pubYear") or row.get("firstPublicationDate")),
                    source="europe_pmc",
                    abstract=abstract,
                    doi=doi,
                    pmid=pmid,
                    url=f"https://europepmc.org/article/MED/{pmid}" if pmid else None,
                    is_open_access=is_oa,
                    fulltext_available=fulltext,
                    snippets=[s for s in snippets if s],
                )
            )
    except Exception as exc:
        logger.warning("Europe PMC search failed: %s", exc)
    return hits


async def search_openalex(query: str, max_results: int) -> list[LiteratureHit]:
    url = "https://api.openalex.org/works"
    params = {"search": query, "per_page": max_results}
    hits: list[LiteratureHit] = []
    try:
        async with httpx.AsyncClient(timeout=get_settings().search_timeout_sec) as client:
            resp = await client.get(url, params=params, headers={"User-Agent": "medimg-literature/1.0"})
            resp.raise_for_status()
            data = resp.json()
        for row in data.get("results", []) or []:
            doi = _norm_doi((row.get("doi") or "").replace("https://doi.org/", "") or None)
            oa_id = row.get("id", "").rsplit("/", 1)[-1] if row.get("id") else None
            oa_status = (row.get("open_access") or {}).get("is_oa", False)
            abstract = _reconstruct_abstract(row.get("abstract_inverted_index"))
            authors = [
                (a.get("author") or {}).get("display_name", "")
                for a in row.get("authorships", [])
                if (a.get("author") or {}).get("display_name")
            ]
            snippets: list[str] = []
            if abstract:
                snippets.append(_snippet_from_text(abstract, query))
            hits.append(
                LiteratureHit(
                    title=row.get("title") or "Untitled",
                    authors=authors,
                    year=row.get("publication_year"),
                    source="openalex",
                    abstract=abstract,
                    doi=doi,
                    openalex_id=oa_id,
                    url=row.get("id"),
                    is_open_access=bool(oa_status),
                    fulltext_available=bool(oa_status),
                    snippets=[s for s in snippets if s],
                )
            )
    except Exception as exc:
        logger.warning("OpenAlex search failed: %s", exc)
    return hits


async def search_pubmed(query: str, max_results: int) -> list[LiteratureHit]:
    base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
    hits: list[LiteratureHit] = []
    try:
        async with httpx.AsyncClient(timeout=get_settings().search_timeout_sec) as client:
            esearch = await client.get(
                f"{base}/esearch.fcgi",
                params={"db": "pubmed", "term": query, "retmax": max_results, "retmode": "json"},
            )
            esearch.raise_for_status()
            ids = esearch.json().get("esearchresult", {}).get("idlist", [])
            if not ids:
                return hits
            efetch = await client.get(
                f"{base}/efetch.fcgi",
                params={"db": "pubmed", "id": ",".join(ids), "retmode": "xml"},
            )
            efetch.raise_for_status()
            root = ET.fromstring(efetch.text)
        for article in root.findall(".//PubmedArticle"):
            medline = article.find("MedlineCitation")
            if medline is None:
                continue
            pmid_el = medline.find("PMID")
            pmid = pmid_el.text if pmid_el is not None else None
            art = medline.find("Article")
            if art is None:
                continue
            title_el = art.find("ArticleTitle")
            title = "".join(title_el.itertext()) if title_el is not None else "Untitled"
            abstract_el = art.find("Abstract")
            abstract = None
            if abstract_el is not None:
                parts = ["".join(a.itertext()) for a in abstract_el.findall("AbstractText")]
                abstract = " ".join(p for p in parts if p).strip() or None
            authors: list[str] = []
            al = art.find("AuthorList")
            if al is not None:
                for au in al.findall("Author"):
                    ln = au.find("LastName")
                    fn = au.find("ForeName")
                    if ln is not None and fn is not None:
                        authors.append(f"{fn.text} {ln.text}")
                    elif ln is not None:
                        authors.append(ln.text or "")
            year = None
            pd = art.find("Journal/JournalIssue/PubDate")
            if pd is not None and pd.find("Year") is not None:
                try:
                    year = int(pd.find("Year").text)  # type: ignore[union-attr]
                except (TypeError, ValueError):
                    year = None
            doi = None
            for id_el in article.findall(".//ArticleId"):
                if id_el.get("IdType") == "doi" and id_el.text:
                    doi = id_el.text
            snippets: list[str] = []
            if abstract:
                snippets.append(_snippet_from_text(abstract, query))
            hits.append(
                LiteratureHit(
                    title=title,
                    authors=authors,
                    year=year,
                    source="pubmed",
                    abstract=abstract,
                    doi=doi,
                    pmid=pmid,
                    url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else None,
                    is_open_access=False,
                    fulltext_available=False,
                    snippets=[s for s in snippets if s],
                )
            )
    except Exception as exc:
        logger.warning("PubMed search failed: %s", exc)
    return hits


async def search_crossref(query: str, max_results: int) -> list[LiteratureHit]:
    url = "https://api.crossref.org/works"
    params = {"query": query, "rows": max_results}
    hits: list[LiteratureHit] = []
    try:
        async with httpx.AsyncClient(timeout=get_settings().search_timeout_sec) as client:
            resp = await client.get(url, params=params, headers={"User-Agent": "medimg-literature/1.0"})
            resp.raise_for_status()
            items = resp.json().get("message", {}).get("items", [])
        for row in items:
            title_list = row.get("title") or []
            title = title_list[0] if title_list else "Untitled"
            authors = []
            for a in row.get("author", []) or []:
                given = a.get("given", "")
                family = a.get("family", "")
                if family:
                    authors.append(f"{given} {family}".strip())
            doi = _norm_doi(row.get("DOI"))
            year = None
            for key in ("published-print", "published-online", "created"):
                parts = (row.get(key) or {}).get("date-parts", [[]])
                if parts and parts[0]:
                    try:
                        year = int(parts[0][0])
                        break
                    except (TypeError, ValueError, IndexError):
                        pass
            abstract = row.get("abstract")
            if abstract:
                abstract = re.sub(r"<[^>]+>", "", abstract).strip()
            snippets: list[str] = []
            if abstract:
                snippets.append(_snippet_from_text(abstract, query))
            hits.append(
                LiteratureHit(
                    title=title,
                    authors=authors,
                    year=year,
                    source="crossref",
                    abstract=abstract,
                    doi=doi,
                    url=f"https://doi.org/{doi}" if doi else None,
                    is_open_access=bool((row.get("license") or [])),
                    fulltext_available=False,
                    snippets=[s for s in snippets if s],
                )
            )
    except Exception as exc:
        logger.warning("Crossref search failed: %s", exc)
    return hits


async def search_online_metadata(query: str, max_results: int) -> list[LiteratureHit]:
    per_source = max(5, max_results // 3)
    europe = await search_europe_pmc(query, per_source)
    openalex = await search_openalex(query, per_source)
    pubmed = await search_pubmed(query, per_source)
    crossref = await search_crossref(query, per_source)
    merged = _merge_hits(europe + openalex + pubmed + crossref)
    return merged[:max_results]


def _parse_author_list(author_string: str | None) -> list[str]:
    if not author_string:
        return []
    return [a.strip() for a in author_string.split(",") if a.strip()]


def _parse_year(value: Any) -> int | None:
    if value is None:
        return None
    s = str(value)[:4]
    try:
        return int(s)
    except ValueError:
        return None


def _reconstruct_abstract(inverted: dict[str, list[int]] | None) -> str | None:
    if not inverted:
        return None
    words: list[tuple[int, str]] = []
    for word, positions in inverted.items():
        for pos in positions:
            words.append((pos, word))
    if not words:
        return None
    words.sort(key=lambda x: x[0])
    return " ".join(w for _, w in words)


def _snippet_from_text(text: str, query: str, window: int = 120) -> str:
    if not text:
        return ""
    lower = text.lower()
    terms = [t for t in re.split(r"\s+", query.lower()) if len(t) > 2]
    best_idx = -1
    for term in terms:
        idx = lower.find(term)
        if idx >= 0:
            best_idx = idx
            break
    if best_idx < 0:
        return text[: window * 2].strip() + ("…" if len(text) > window * 2 else "")
    start = max(0, best_idx - window // 2)
    end = min(len(text), best_idx + window)
    snippet = text[start:end].strip()
    if start > 0:
        snippet = "…" + snippet
    if end < len(text):
        snippet = snippet + "…"
    return snippet
