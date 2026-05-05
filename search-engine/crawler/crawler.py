"""BFS web crawler with robots.txt compliance and duplicate URL detection."""

import time
import hashlib
from collections import deque
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup


class Crawler:
    def __init__(
        self,
        seed_urls: list[str],
        max_pages: int = 50,
        max_depth: int = 3,
        delay: float = 1.0,
        user_agent: str = "MiniSearchBot/1.0",
    ):
        self.seed_urls = seed_urls
        self.max_pages = max_pages
        self.max_depth = max_depth
        self.delay = delay
        self.user_agent = user_agent

        self.visited: set[str] = set()
        self.content_hashes: set[str] = set()
        self._robots_cache: dict[str, RobotFileParser] = {}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def crawl(self) -> list[dict]:
        """Crawl from seed URLs and return a list of document dicts."""
        queue: deque[tuple[str, int]] = deque()
        for url in self.seed_urls:
            queue.append((url, 0))

        docs = []

        while queue and len(docs) < self.max_pages:
            url, depth = queue.popleft()
            if url in self.visited or depth > self.max_depth:
                continue
            if not self._can_fetch(url):
                continue

            self.visited.add(url)
            doc = self._fetch(url)
            if doc is None:
                continue

            content_hash = hashlib.md5(doc["text"].encode()).hexdigest()
            if content_hash in self.content_hashes:
                continue
            self.content_hashes.add(content_hash)

            docs.append(doc)
            print(f"[crawler] {len(docs):>3}  {url[:80]}")

            if depth < self.max_depth:
                for link in doc.pop("_links", []):
                    if link not in self.visited:
                        queue.append((link, depth + 1))

            time.sleep(self.delay)

        return docs

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _fetch(self, url: str) -> dict | None:
        try:
            resp = requests.get(
                url,
                headers={"User-Agent": self.user_agent},
                timeout=10,
            )
            if resp.status_code != 200:
                return None
            if "text/html" not in resp.headers.get("Content-Type", ""):
                return None
        except requests.RequestException:
            return None

        soup = BeautifulSoup(resp.text, "html.parser")

        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()

        title = soup.title.string.strip() if soup.title else url
        text = " ".join(soup.get_text(separator=" ").split())

        links = []
        base = urlparse(url)
        for a in soup.find_all("a", href=True):
            href = urljoin(url, a["href"])
            parsed = urlparse(href)
            if parsed.scheme in ("http", "https") and parsed.netloc == base.netloc:
                links.append(href.split("#")[0])  # strip fragments

        return {
            "url": url,
            "title": title,
            "text": text,
            "_links": list(set(links)),
        }

    def _can_fetch(self, url: str) -> bool:
        parsed = urlparse(url)
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        if robots_url not in self._robots_cache:
            rp = RobotFileParser()
            rp.set_url(robots_url)
            try:
                rp.read()
            except Exception:
                rp = None
            self._robots_cache[robots_url] = rp
        rp = self._robots_cache[robots_url]
        if rp is None:
            return True
        return rp.can_fetch(self.user_agent, url)
