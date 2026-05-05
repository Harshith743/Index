"""BM25 (Okapi BM25) ranking.

score(q, d) = sum over terms t of:
  IDF(t) * (tf(t,d) * (k1+1)) / (tf(t,d) + k1*(1 - b + b*|d|/avgdl))

Default parameters: k1=1.5, b=0.75
"""

import math
from indexer.indexer import Indexer


def score_bm25(
    query_terms: list[str],
    indexer: Indexer,
    meta: dict,
    k1: float = 1.5,
    b: float = 0.75,
) -> dict[int, float]:
    N = meta["total_docs"]
    avgdl = meta["avg_doc_length"] or 1

    scores: dict[int, float] = {}

    for term in query_terms:
        postings = indexer.postings(term)
        df = len(postings)
        if df == 0:
            continue
        idf = math.log((N - df + 0.5) / (df + 0.5) + 1)

        for doc_id, data in postings.items():
            dl = indexer.doc_store[doc_id]["length"]
            tf = data["tf"]
            numerator = tf * (k1 + 1)
            denominator = tf + k1 * (1 - b + b * dl / avgdl)
            scores[doc_id] = scores.get(doc_id, 0.0) + idf * numerator / denominator

    return scores
