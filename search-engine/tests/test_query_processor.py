import tempfile
from pathlib import Path
from indexer.indexer import Indexer
from query.processor import QueryProcessor


def _build_proc(tmp_path: Path) -> QueryProcessor:
    idx = Indexer(tmp_path)
    idx.add_document(1, "http://a.com", "Python Search Engine", "Python is used for building search engines with inverted index")
    idx.add_document(2, "http://b.com", "Machine Learning", "Machine learning algorithms use Python for data science")
    idx.add_document(3, "http://c.com", "Web Crawler", "A web crawler downloads pages for search engine indexing")
    return QueryProcessor(idx)


def test_returns_results(tmp_path):
    proc = _build_proc(tmp_path)
    results = proc.search("python search")
    assert len(results) > 0


def test_top_k_respected(tmp_path):
    proc = _build_proc(tmp_path)
    results = proc.search("python", top_k=1)
    assert len(results) <= 1


def test_bm25_vs_tfidf(tmp_path):
    proc = _build_proc(tmp_path)
    r_bm25 = proc.search("python", ranker="bm25")
    r_tfidf = proc.search("python", ranker="tfidf")
    assert len(r_bm25) > 0
    assert len(r_tfidf) > 0


def test_snippet_contains_mark(tmp_path):
    proc = _build_proc(tmp_path)
    results = proc.search("python")
    assert any("<mark>" in r.snippet for r in results)


def test_phrase_search(tmp_path):
    proc = _build_proc(tmp_path)
    results = proc.search('"machine learning"', phrase=True)
    # doc 2 has "machine learning" as consecutive tokens after preprocessing
    doc_ids = [r.doc_id for r in results]
    assert 2 in doc_ids


def test_empty_query(tmp_path):
    proc = _build_proc(tmp_path)
    results = proc.search("")
    assert results == []
