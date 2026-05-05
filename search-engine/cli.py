#!/usr/bin/env python3
"""CLI for the mini search engine.

Usage:
  python cli.py index              -- index the bundled corpus
  python cli.py search "query"     -- search with BM25
  python cli.py search "query" --tfidf
  python cli.py search '"phrase query"'  -- phrase search
  python cli.py suggest "pref"     -- autocomplete
  python cli.py stats              -- index statistics
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from indexer.indexer import Indexer
from query.processor import QueryProcessor
from autocomplete.trie import Trie

INDEX_DIR = ROOT / "data" / "index"
CORPUS_PATH = ROOT / "data" / "corpus" / "docs.json"


def _load_indexer() -> Indexer:
    try:
        return Indexer.load(INDEX_DIR)
    except FileNotFoundError:
        print("No index found. Run:  python cli.py index")
        sys.exit(1)


def cmd_index(args):
    path = Path(args.corpus) if args.corpus else CORPUS_PATH
    if not path.exists():
        print(f"Corpus not found: {path}")
        sys.exit(1)
    docs = json.loads(path.read_text(encoding="utf-8"))
    idx = Indexer(INDEX_DIR)
    idx.add_documents(docs)
    idx.save()
    print(f"Done. {len(idx.doc_store)} docs, {len(idx.index)} terms indexed.")


def cmd_search(args):
    idx = _load_indexer()
    proc = QueryProcessor(idx)
    ranker = "tfidf" if args.tfidf else "bm25"
    results = proc.search(args.query, top_k=args.top_k, ranker=ranker)
    if not results:
        print("No results found.")
        return
    print(f"\n{len(results)} result(s) for '{args.query}'  [{ranker}]\n")
    for i, r in enumerate(results, 1):
        print(f"  {i}. {r.title}  (score={r.score})")
        print(f"     {r.url}")
        snippet = r.snippet.replace("<mark>", ">>").replace("</mark>", "<<")
        print(f"     {snippet[:120]}")
        print()


def cmd_suggest(args):
    idx = _load_indexer()
    trie = Trie.from_index(idx.index)
    suggestions = trie.suggest(args.prefix.lower(), limit=args.limit)
    if suggestions:
        print(f"Suggestions for '{args.prefix}':")
        for s in suggestions:
            print(f"  {s}")
    else:
        print(f"No suggestions for '{args.prefix}'.")


def cmd_stats(args):
    idx = _load_indexer()
    meta = idx.get_meta()
    print(f"Documents : {meta['total_docs']}")
    print(f"Terms     : {len(idx.index)}")
    print(f"Avg length: {meta['avg_doc_length']:.1f} tokens")


def main():
    parser = argparse.ArgumentParser(description="Mini Search Engine CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_idx = sub.add_parser("index", help="Build index from corpus")
    p_idx.add_argument("--corpus", default=None, help="Path to corpus JSON")

    p_search = sub.add_parser("search", help="Search the index")
    p_search.add_argument("query")
    p_search.add_argument("--top-k", type=int, default=5)
    p_search.add_argument("--tfidf", action="store_true")

    p_sug = sub.add_parser("suggest", help="Autocomplete prefix")
    p_sug.add_argument("prefix")
    p_sug.add_argument("--limit", type=int, default=10)

    sub.add_parser("stats", help="Show index stats")

    args = parser.parse_args()
    {"index": cmd_index, "search": cmd_search, "suggest": cmd_suggest, "stats": cmd_stats}[
        args.cmd
    ](args)


if __name__ == "__main__":
    main()
