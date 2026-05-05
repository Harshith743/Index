from preprocessing.pipeline import preprocess


def test_basic_tokens():
    tokens = preprocess("The cats are running quickly.")
    assert "cat" in tokens
    # context-free lemmatizer keeps verb/adverb surface forms
    assert "running" in tokens or "run" in tokens
    assert "quickly" in tokens or "quick" in tokens


def test_stopwords_removed():
    tokens = preprocess("the and is are")
    assert tokens == []


def test_lowercasing():
    tokens = preprocess("Python PYTHON python")
    assert len(set(tokens)) == 1


def test_punctuation_stripped():
    tokens = preprocess("hello, world!")
    assert "hello" in tokens
    assert "world" in tokens
    assert "," not in tokens
