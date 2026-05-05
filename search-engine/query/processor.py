"""Query processor: preprocess → postings → score → phrase filter → top-K → snippets."""

import re
from dataclasses import dataclass, field

from preprocessing.pipeline import preprocess
from indexer.indexer import Indexer
from ranker.bm25 import score_bm25
from ranker.tfidf import score_tfidf


@dataclass
class SearchResult:
    doc_id: int
    url: str
    title: str
    snippet: str
    score: float
    matched_terms: list[str] = field(default_factory=list)


class QueryProcessor:
    def __init__(self, indexer: Indexer):
        self.indexer = indexer
        self.meta = indexer.get_meta()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def search(
        self,
        query: str,
        top_k: int = 10,
        ranker: str = "bm25",
        phrase: bool = False,
    ) -> list[SearchResult]:
        """Run a search query and return ranked results."""
        is_phrase = phrase or (query.startswith('"') and query.endswith('"'))
        clean_query = query.strip('"')
        terms = preprocess(clean_query)

        if not terms:
            return []

        if ranker == "tfidf":
            scores = score_tfidf(terms, self.indexer, self.meta)
        else:
            scores = score_bm25(terms, self.indexer, self.meta)

        if is_phrase:
            scores = self._filter_phrase(terms, scores)

        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:top_k]

        results = []
        for doc_id, score in ranked:
            doc = self.indexer.doc_store.get(doc_id)
            if not doc:
                continue
            snippet = self._extract_snippet(doc["text"], terms)
            results.append(
                SearchResult(
                    doc_id=doc_id,
                    url=doc["url"],
                    title=doc["title"],
                    snippet=snippet,
                    score=round(score, 4),
                    matched_terms=terms,
                )
            )
        return results

    # ------------------------------------------------------------------
    # Phrase search
    # ------------------------------------------------------------------

    def _filter_phrase(
        self, terms: list[str], scores: dict[int, float]
    ) -> dict[int, float]:
        """Keep only docs where terms appear consecutively."""
        filtered = {}
        for doc_id, score in scores.items():
            if self._has_phrase(doc_id, terms):
                filtered[doc_id] = score
        return filtered

    def _has_phrase(self, doc_id: int, terms: list[str]) -> bool:
        if not terms:
            return False
        first_postings = self.indexer.postings(terms[0]).get(doc_id)
        if not first_postings:
            return False
        start_positions = first_postings["positions"]

        for start in start_positions:
            found = True
            for offset, term in enumerate(terms[1:], 1):
                posting = self.indexer.postings(term).get(doc_id)
                if not posting or (start + offset) not in posting["positions"]:
                    found = False
                    break
            if found:
                return True
        return False

    # ------------------------------------------------------------------
    # Snippet extraction with highlighting
    # ------------------------------------------------------------------

    def _extract_snippet(
        self, text: str, terms: list[str], window: int = 40
    ) -> str:
        """Find the best passage and highlight matched terms."""
        words = text.split()
        best_start = 0
        best_count = -1

        term_set = set(terms)
        for i in range(len(words)):
            chunk = words[i : i + window]
            count = sum(
                1 for w in chunk if any(t in w.lower() for t in term_set)
            )
            if count > best_count:
                best_count = count
                best_start = i

        passage = " ".join(words[best_start : best_start + window])
        passage = self._highlight(passage, terms)
        return passage + ("..." if best_start + window < len(words) else "")

    def _highlight(self, text: str, terms: list[str]) -> str:
        """Wrap matched terms with <mark> tags."""
        for term in terms:
            pattern = re.compile(re.escape(term), re.IGNORECASE)
            text = pattern.sub(lambda m: f"<mark>{m.group()}</mark>", text)
        return text
