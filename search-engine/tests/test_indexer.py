import tempfile
from pathlib import Path
from indexer.indexer import Indexer


def _sample_indexer(tmp_path: Path) -> Indexer:
    idx = Indexer(tmp_path)
    idx.add_document(1, "http://a.com", "Python Search", "Python is a programming language for search engines")
    idx.add_document(2, "http://b.com", "Machine Learning", "Machine learning uses Python and algorithms")
    return idx


def test_term_in_index(tmp_path):
    idx = _sample_indexer(tmp_path)
    assert "python" in idx.index


def test_positions_stored(tmp_path):
    idx = _sample_indexer(tmp_path)
    postings = idx.postings("python")
    assert 1 in postings
    assert len(postings[1]["positions"]) > 0


def test_tf_correct(tmp_path):
    idx = _sample_indexer(tmp_path)
    postings = idx.postings("python")
    assert postings[1]["tf"] >= 1


def test_save_and_load(tmp_path):
    idx = _sample_indexer(tmp_path)
    idx.save()
    loaded = Indexer.load(tmp_path)
    assert "python" in loaded.index
    assert 1 in loaded.doc_store
