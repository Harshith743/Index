"""Text preprocessing: lowercase → strip punctuation → tokenize → stopword removal → lemmatize."""

import re
import string
from pathlib import Path

_nltk_ready = False


def _ensure_nltk():
    global _nltk_ready
    if _nltk_ready:
        return
    import nltk
    resources = {
        "punkt_tab": "tokenizers/punkt_tab",
        "stopwords": "corpora/stopwords",
        "wordnet": "corpora/wordnet",
        "averaged_perceptron_tagger_eng": "taggers/averaged_perceptron_tagger_eng",
    }
    for package, path in resources.items():
        try:
            nltk.data.find(path)
        except LookupError:
            nltk.download(package, quiet=True)
    _nltk_ready = True


def preprocess(text: str, lemmatize: bool = True) -> list[str]:
    """Return list of normalized tokens from raw text.

    Uses context-free (noun-default) lemmatization so queries and documents
    always produce the same token for the same surface form.
    """
    _ensure_nltk()
    from nltk.tokenize import word_tokenize
    from nltk.corpus import stopwords
    from nltk.stem import WordNetLemmatizer

    text = text.lower()
    text = re.sub(r"[" + re.escape(string.punctuation) + r"]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()

    tokens = word_tokenize(text)

    stop = set(stopwords.words("english"))
    tokens = [t for t in tokens if t not in stop and len(t) > 1]

    if lemmatize:
        lem = WordNetLemmatizer()
        tokens = [lem.lemmatize(t) for t in tokens]

    return tokens
