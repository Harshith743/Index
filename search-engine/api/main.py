"""FastAPI search engine API.

Primary:  Serper.dev (Google results via REST API)
Fallback: Local BM25/TF-IDF when Serper quota is exhausted or key missing

Endpoints:
  GET  /search?q=...&top_k=10&ranker=serper|bm25|tfidf&phrase=false
  GET  /suggest?q=...&limit=10
  POST /index/corpus
  POST /index/crawl
  GET  /stats
  GET  /health
"""

import json
import os
import re
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

load_dotenv()
SERPER_API_KEY = os.getenv("SERPER_API_KEY", "")

ROOT = Path(__file__).parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from indexer.indexer import Indexer
from query.processor import QueryProcessor, SearchResult
from autocomplete.trie import Trie
from crawler.crawler import Crawler

CORPUS_PATH = ROOT / "data" / "corpus" / "wiki_corpus.json"
INDEX_DIR   = ROOT / "data" / "index"

_indexer:   Indexer        | None = None
_processor: QueryProcessor | None = None
_trie:      Trie           | None = None


def _load_or_build_index():
    global _indexer, _processor, _trie
    try:
        _indexer = Indexer.load(INDEX_DIR)
        print(f"Loaded local index ({len(_indexer.doc_store)} docs).")
    except FileNotFoundError:
        print("No saved index — building from corpus...")
        _indexer = Indexer(INDEX_DIR)
        corpus = CORPUS_PATH if CORPUS_PATH.exists() else ROOT / "data" / "corpus" / "docs.json"
        docs = json.loads(corpus.read_text(encoding="utf-8"))
        _indexer.add_documents(docs)
        _indexer.save()
    _processor = QueryProcessor(_indexer)
    _trie = Trie.from_index(_indexer.index)


@asynccontextmanager
async def lifespan(app: FastAPI):
    _load_or_build_index()
    yield


app = FastAPI(
    title="Index Search Engine",
    description="Google results via Serper, with local BM25 fallback.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Response schemas ──────────────────────────────────────────────────────

class SearchResultOut(BaseModel):
    doc_id: int
    url: str
    title: str
    snippet: str
    score: float
    matched_terms: list[str]


class AnswerBox(BaseModel):
    title: str
    answer: str
    source: str


class SearchResponse(BaseModel):
    query: str
    ranker: str
    total: int
    page: int = 1
    results: list[SearchResultOut]
    answer_box: AnswerBox | None = None
    related_searches: list[str] = []


class SuggestResponse(BaseModel):
    prefix: str
    suggestions: list[str]


class StatsResponse(BaseModel):
    total_docs: int
    total_terms: int
    avg_doc_length: float


class IndexCorpusRequest(BaseModel):
    corpus_path: str | None = None


class CrawlRequest(BaseModel):
    seed_urls: list[str]
    max_pages: int = 20
    max_depth: int = 2
    delay: float = 1.0


class ImageResultOut(BaseModel):
    title: str
    image_url: str
    thumbnail_url: str
    source: str
    link: str


class ImageResponse(BaseModel):
    query: str
    total: int
    results: list[ImageResultOut]


class NewsResultOut(BaseModel):
    title: str
    link: str
    snippet: str
    date: str
    source: str
    thumbnail_url: str | None = None


class NewsResponse(BaseModel):
    query: str
    total: int
    results: list[NewsResultOut]


# ── Serper integration ────────────────────────────────────────────────────

def _highlight(text: str, terms: list[str]) -> str:
    for term in terms:
        if len(term) < 3:
            continue
        pattern = re.compile(re.escape(term), re.IGNORECASE)
        text = pattern.sub(lambda m: f"<mark>{m.group()}</mark>", text)
    return text


async def _serper_search(query: str, num: int = 10, page: int = 1) -> dict:
    async with httpx.AsyncClient() as client:
        r = await client.post(
            "https://google.serper.dev/search",
            json={"q": query, "num": num, "page": page},
            headers={
                "X-API-KEY": SERPER_API_KEY,
                "Content-Type": "application/json",
            },
            timeout=10,
        )
        r.raise_for_status()
        return r.json()


async def _serper_images(query: str, num: int = 10) -> dict:
    async with httpx.AsyncClient() as client:
        r = await client.post(
            "https://google.serper.dev/images",
            json={"q": query, "num": num},
            headers={"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"},
            timeout=10,
        )
        r.raise_for_status()
        return r.json()


async def _serper_news(query: str, num: int = 10) -> dict:
    async with httpx.AsyncClient() as client:
        r = await client.post(
            "https://google.serper.dev/news",
            json={"q": query, "num": num},
            headers={"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"},
            timeout=10,
        )
        r.raise_for_status()
        return r.json()


def _normalize_serper(data: dict, query: str, page: int = 1) -> SearchResponse:
    terms = [t.lower() for t in re.sub(r"[^\w\s]", "", query).split() if len(t) > 2]
    organic = data.get("organic", [])

    results = []
    for i, item in enumerate(organic):
        snippet = _highlight(item.get("snippet", ""), terms)
        results.append(SearchResultOut(
            doc_id=i + 1,
            url=item.get("link", ""),
            title=item.get("title", ""),
            snippet=snippet,
            score=round(1.0 / (i + 1), 4),
            matched_terms=terms,
        ))

    # Answer box — page 1 only; try answerBox first, then knowledgeGraph
    answer_box = None
    if page == 1:
        for key in ("answerBox", "knowledgeGraph"):
            ab = data.get(key)
            if ab:
                answer = (
                    ab.get("answer")
                    or ab.get("snippet")
                    or ab.get("description")
                    or ""
                )
                if answer:
                    answer_box = AnswerBox(
                        title=ab.get("title", ""),
                        answer=answer,
                        source=ab.get("link") or ab.get("sitelinks", [{}])[0].get("link", ""),
                    )
                    break

    related = [r["query"] for r in data.get("relatedSearches", []) if "query" in r] if page == 1 else []

    return SearchResponse(
        query=query,
        ranker="serper",
        total=len(results),
        page=page,
        results=results,
        answer_box=answer_box,
        related_searches=related,
    )


# ── Local BM25 normalizer ────────────────────────────────────────────────

def _normalize_local(results: list[SearchResult], query: str, ranker: str) -> SearchResponse:
    return SearchResponse(
        query=query,
        ranker=ranker,
        total=len(results),
        results=[
            SearchResultOut(
                doc_id=r.doc_id,
                url=r.url,
                title=r.title,
                snippet=r.snippet,
                score=r.score,
                matched_terms=r.matched_terms,
            )
            for r in results
        ],
    )


# ── Endpoints ─────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "serper": bool(SERPER_API_KEY)}


@app.get("/search", response_model=SearchResponse)
async def search(
    q: str = Query(..., description="Search query"),
    top_k: int = Query(10, ge=1, le=50),
    ranker: Literal["serper", "bm25", "tfidf"] = Query(
        "serper" if SERPER_API_KEY else "bm25"
    ),
    phrase: bool = Query(False),
    page: int = Query(1, ge=1),
):
    # ── Serper path ──────────────────────────────────────────────────────
    if ranker == "serper" and SERPER_API_KEY:
        try:
            data = await _serper_search(q, num=min(top_k, 10), page=page)
            return _normalize_serper(data, q, page)
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 429:
                print("Serper quota exhausted, falling back to local BM25.")
            else:
                raise HTTPException(status_code=502, detail=f"Serper error: {e.response.status_code}")
        except httpx.RequestError:
            print("Serper unreachable, falling back to local BM25.")

    # ── Local BM25/TF-IDF fallback ───────────────────────────────────────
    if _processor is None:
        raise HTTPException(status_code=503, detail="Local index not loaded.")
    local_ranker = "tfidf" if ranker == "tfidf" else "bm25"
    all_results = _processor.search(q, top_k=min(top_k * page, 50), ranker=local_ranker, phrase=phrase)
    page_results = all_results[(page - 1) * top_k : page * top_k]
    resp = _normalize_local(page_results, q, local_ranker)
    resp.page = page
    return resp


@app.get("/search/images", response_model=ImageResponse)
async def search_images(
    q: str = Query(..., description="Search query"),
    num: int = Query(10, ge=1, le=10),
):
    if not SERPER_API_KEY:
        raise HTTPException(status_code=503, detail="Serper API key not configured.")
    try:
        data = await _serper_images(q, num=num)
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=502, detail=f"Serper error: {e.response.status_code}")
    except httpx.RequestError:
        raise HTTPException(status_code=503, detail="Serper unreachable.")
    results = [
        ImageResultOut(
            title=item.get("title", ""),
            image_url=item.get("imageUrl", ""),
            thumbnail_url=item.get("thumbnailUrl", ""),
            source=item.get("source", ""),
            link=item.get("link", ""),
        )
        for item in data.get("images", [])
    ]
    return ImageResponse(query=q, total=len(results), results=results)


@app.get("/search/news", response_model=NewsResponse)
async def search_news(
    q: str = Query(..., description="Search query"),
    num: int = Query(10, ge=1, le=10),
):
    if not SERPER_API_KEY:
        raise HTTPException(status_code=503, detail="Serper API key not configured.")
    try:
        data = await _serper_news(q, num=num)
    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=502, detail=f"Serper error: {e.response.status_code}")
    except httpx.RequestError:
        raise HTTPException(status_code=503, detail="Serper unreachable.")
    results = [
        NewsResultOut(
            title=item.get("title", ""),
            link=item.get("link", ""),
            snippet=item.get("snippet", ""),
            date=item.get("date", ""),
            source=item.get("source", ""),
            thumbnail_url=item.get("imageUrl"),
        )
        for item in data.get("news", [])
    ]
    return NewsResponse(query=q, total=len(results), results=results)


@app.get("/suggest", response_model=SuggestResponse)
async def suggest(
    q: str = Query(...),
    limit: int = Query(10, ge=1, le=30),
):
    if _trie is None:
        raise HTTPException(status_code=503, detail="Index not loaded.")
    from preprocessing.pipeline import preprocess
    tokens = preprocess(q, lemmatize=False)
    prefix = tokens[-1] if tokens else q.lower()
    suggestions = _trie.suggest(prefix, limit=limit)
    return SuggestResponse(prefix=prefix, suggestions=suggestions)


@app.get("/stats", response_model=StatsResponse)
async def stats():
    if _indexer is None:
        raise HTTPException(status_code=503, detail="Index not loaded.")
    meta = _indexer.get_meta()
    return StatsResponse(
        total_docs=meta["total_docs"],
        total_terms=len(_indexer.index),
        avg_doc_length=round(meta["avg_doc_length"], 2),
    )


@app.post("/index/corpus")
async def index_corpus(req: IndexCorpusRequest = IndexCorpusRequest()):
    global _indexer, _processor, _trie
    path = Path(req.corpus_path) if req.corpus_path else CORPUS_PATH
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Corpus not found: {path}")
    docs = json.loads(path.read_text(encoding="utf-8"))
    _indexer = Indexer(INDEX_DIR)
    _indexer.add_documents(docs)
    _indexer.save()
    _processor = QueryProcessor(_indexer)
    _trie = Trie.from_index(_indexer.index)
    return {"indexed": len(docs), "terms": len(_indexer.index)}


@app.post("/index/crawl")
async def index_crawl(req: CrawlRequest):
    global _indexer, _processor, _trie
    crawler = Crawler(
        seed_urls=req.seed_urls,
        max_pages=req.max_pages,
        max_depth=req.max_depth,
        delay=req.delay,
    )
    docs = crawler.crawl()
    if not docs:
        raise HTTPException(status_code=422, detail="No pages could be crawled.")
    for i, doc in enumerate(docs, start=1):
        doc["id"] = i
    if _indexer is None:
        _indexer = Indexer(INDEX_DIR)
    _indexer.add_documents(docs)
    _indexer.save()
    _processor = QueryProcessor(_indexer)
    _trie = Trie.from_index(_indexer.index)
    return {"crawled": len(docs), "terms": len(_indexer.index)}
