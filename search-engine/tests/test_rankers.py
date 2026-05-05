import tempfile
from pathlib import Path
from indexer.indexer import Indexer
from ranker.bm25 import score_bm25
from ranker.tfidf import score_tfidf


def _build_idx(tmp_path: Path) -> Indexer:
    idx = Indexer(tmp_path)
    idx.add_document(1, "http://a.com", "Python", "Python is a programming language used for machine learning")
    idx.add_document(2, "http://b.com", "Java", "Java is an object oriented programming language")
    idx.add_document(3, "http://c.com", "Search", "Search engines use inverted index and ranking algorithms")
    return idx


def test_bm25_ranks_relevant_higher(tmp_path):
    idx = _build_idx(tmp_path)
    meta = idx.get_meta()
    scores = score_bm25(["python"], idx, meta)
    assert 1 in scores
    assert scores[1] > scores.get(2, 0)


def test_tfidf_ranks_relevant_higher(tmp_path):
    idx = _build_idx(tmp_path)
    meta = idx.get_meta()
    scores = score_tfidf(["python"], idx, meta)
    assert 1 in scores
    assert scores[1] > scores.get(2, 0)


def test_missing_term_returns_empty(tmp_path):
    idx = _build_idx(tmp_path)
    meta = idx.get_meta()
    scores = score_bm25(["xyznonexistent"], idx, meta)
    assert scores == {}
