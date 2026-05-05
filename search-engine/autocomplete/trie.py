"""Prefix trie for autocomplete suggestions, ranked by document frequency."""

from __future__ import annotations
from dataclasses import dataclass, field


@dataclass
class TrieNode:
    children: dict[str, "TrieNode"] = field(default_factory=dict)
    is_end: bool = False
    df: int = 0  # document frequency — used for ranking suggestions


class Trie:
    def __init__(self):
        self.root = TrieNode()

    def insert(self, word: str, df: int = 1) -> None:
        node = self.root
        for ch in word:
            if ch not in node.children:
                node.children[ch] = TrieNode()
            node = node.children[ch]
        node.is_end = True
        node.df = max(node.df, df)

    def suggest(self, prefix: str, limit: int = 10) -> list[str]:
        """Return up to `limit` completions of `prefix`, sorted by df descending."""
        node = self.root
        for ch in prefix:
            if ch not in node.children:
                return []
            node = node.children[ch]

        results: list[tuple[int, str]] = []
        self._collect(node, prefix, results)
        results.sort(key=lambda x: x[0], reverse=True)
        return [word for _, word in results[:limit]]

    def _collect(
        self, node: TrieNode, current: str, results: list[tuple[int, str]]
    ) -> None:
        if node.is_end:
            results.append((node.df, current))
        for ch, child in node.children.items():
            self._collect(child, current + ch, results)

    @classmethod
    def from_index(cls, index: dict) -> "Trie":
        """Build a Trie from an inverted index dict: {term: {doc_id: ...}}."""
        trie = cls()
        for term, postings in index.items():
            trie.insert(term, df=len(postings))
        return trie
