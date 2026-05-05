from autocomplete.trie import Trie


def test_exact_word():
    t = Trie()
    t.insert("python", df=5)
    assert "python" in t.suggest("python")


def test_prefix_match():
    t = Trie()
    t.insert("python", df=5)
    t.insert("pytorch", df=3)
    t.insert("pypi", df=2)
    results = t.suggest("py")
    assert "python" in results
    assert "pytorch" in results


def test_ranking_by_df():
    t = Trie()
    t.insert("search", df=10)
    t.insert("searcher", df=2)
    results = t.suggest("search")
    assert results[0] == "search"


def test_no_match():
    t = Trie()
    t.insert("hello", df=1)
    assert t.suggest("xyz") == []


def test_from_index():
    fake_index = {
        "inverted": {1: {}, 2: {}},
        "index": {1: {}},
        "search": {1: {}, 2: {}, 3: {}},
    }
    trie = Trie.from_index(fake_index)
    results = trie.suggest("inv")
    assert "inverted" in results
