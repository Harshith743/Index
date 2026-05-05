"""TF-IDF scoring: score(t,d) = tf(t,d) * log(N / df(t))."""

import math
from indexer.indexer import Indexer


def score_tfidf(
    query_terms: list[str],
    indexer: Indexer,
    meta: dict,
) -> dict[int, float]:
    N = meta["total_docs"]
    scores: dict[int, float] = {}

    for term in query_terms:
        postings = indexer.postings(term)
        df = len(postings)
        if df == 0:
            continue
        idf = math.log((N + 1) / (df + 1)) + 1  # smoothed IDF

        for doc_id, data in postings.items():
            tf = 1 + math.log(data["tf"]) if data["tf"] > 0 else 0  # log-norm TF
            scores[doc_id] = scores.get(doc_id, 0.0) + tf * idf

    return scores
