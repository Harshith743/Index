"""Build and persist an inverted index with TF and positional data.

Index structure:
  {term: {doc_id: {"tf": int, "positions": [int, ...]}}}

Doc store:
  {doc_id: {"url": str, "title": str, "length": int, "text": str}}

Global metadata (index/meta.json):
  {"total_docs": int, "avg_doc_length": float}
"""

import json
import sqlite3
from pathlib import Path
from collections import defaultdict

from preprocessing.pipeline import preprocess

INDEX_DIR = Path(__file__).parent.parent / "data" / "index"


class Indexer:
    def __init__(self, index_dir: Path = INDEX_DIR):
        self.index_dir = index_dir
        self.index_dir.mkdir(parents=True, exist_ok=True)
        self.index: dict[str, dict[int, dict]] = defaultdict(dict)
        self.doc_store: dict[int, dict] = {}

    # ------------------------------------------------------------------
    # Ingestion
    # ------------------------------------------------------------------

    def add_document(self, doc_id: int, url: str, title: str, text: str) -> None:
        tokens = preprocess(f"{title} {text}")
        length = len(tokens)

        self.doc_store[doc_id] = {
            "url": url,
            "title": title,
            "length": length,
            "text": text,
        }

        tf_map: dict[str, list[int]] = defaultdict(list)
        for pos, token in enumerate(tokens):
            tf_map[token].append(pos)

        for term, positions in tf_map.items():
            self.index[term][doc_id] = {
                "tf": len(positions),
                "positions": positions,
            }

    def add_documents(self, docs: list[dict]) -> None:
        for doc in docs:
            self.add_document(
                doc_id=doc["id"],
                url=doc.get("url", ""),
                title=doc.get("title", ""),
                text=doc.get("text", ""),
            )

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save(self) -> None:
        (self.index_dir / "index.json").write_text(
            json.dumps(self.index, indent=2), encoding="utf-8"
        )
        (self.index_dir / "doc_store.json").write_text(
            json.dumps(self.doc_store, indent=2), encoding="utf-8"
        )
        total = len(self.doc_store)
        avg_len = (
            sum(d["length"] for d in self.doc_store.values()) / total if total else 0
        )
        (self.index_dir / "meta.json").write_text(
            json.dumps({"total_docs": total, "avg_doc_length": avg_len}, indent=2),
            encoding="utf-8",
        )
        print(f"Index saved: {total} docs, {len(self.index)} unique terms.")

    @classmethod
    def load(cls, index_dir: Path = INDEX_DIR) -> "Indexer":
        idx = cls(index_dir)
        index_path = index_dir / "index.json"
        doc_path = index_dir / "doc_store.json"
        if not index_path.exists() or not doc_path.exists():
            raise FileNotFoundError(
                f"No saved index found in {index_dir}. Run the indexer first."
            )
        raw = json.loads(index_path.read_text(encoding="utf-8"))
        # JSON keys are strings; convert doc_id keys back to int
        for term, postings in raw.items():
            idx.index[term] = {int(k): v for k, v in postings.items()}
        raw_docs = json.loads(doc_path.read_text(encoding="utf-8"))
        idx.doc_store = {int(k): v for k, v in raw_docs.items()}
        return idx

    def get_meta(self) -> dict:
        meta_path = self.index_dir / "meta.json"
        if meta_path.exists():
            return json.loads(meta_path.read_text(encoding="utf-8"))
        return {"total_docs": len(self.doc_store), "avg_doc_length": 0}

    # ------------------------------------------------------------------
    # Lookup helpers
    # ------------------------------------------------------------------

    def postings(self, term: str) -> dict[int, dict]:
        return self.index.get(term, {})

    def all_terms(self) -> list[str]:
        return list(self.index.keys())
