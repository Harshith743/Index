# Index Search Engine

A full-stack search engine with a dark, animated web UI and a Python backend.  
Web searches are powered by **Serper.dev** (Google results), with a local **BM25/TF-IDF** index as a fallback when the API key is absent or the quota is exhausted.

---

## Features

| Area | Details |
|------|---------|
| **Web search** | Google results via Serper.dev — organic results, featured snippets, knowledge graph, related searches |
| **Images & News** | Dedicated tabs pulling from Serper's `/images` and `/news` endpoints |
| **Local fallback** | BM25 and TF-IDF rankers over a bundled 248-document Wikipedia corpus |
| **Phrase search** | `"machine learning"` matches only exact consecutive terms |
| **Autocomplete** | Trie-based prefix suggestions populated from the inverted index |
| **Web crawler** | BFS crawler with robots.txt compliance and duplicate URL detection |
| **Pagination** | Up to 10 pages via Serper's `page` parameter; local index sliced accordingly |
| **Search history** | Last queries stored in `localStorage`, surfaced on the home page |
| **Keyboard shortcut** | Press `/` anywhere on the results page to focus the search box |
| **Skeleton UI** | Shimmer placeholders shown while results load |
| **Settings** | Persistent engine, result count, and UI preferences via `localStorage` |

---

## Project Structure

```
Index/
├── index.html          — Home page (star-field animation, search bar, history)
├── results.html        — Results page (Web / Images / News tabs, pagination)
├── about.html          — About page
├── privacy.html        — Privacy policy
├── settings.html       — User preferences (engine, result count, API URL)
├── help.html           — FAQ, keyboard shortcuts, API reference
│
└── search-engine/      — Python backend
    ├── api/            — FastAPI REST API
    ├── autocomplete/   — Trie prefix suggestions
    ├── crawler/        — BFS web crawler
    ├── indexer/        — Inverted index with TF + position storage
    ├── preprocessing/  — Tokenize, stopwords, lemmatize (NLTK)
    ├── query/          — Query processor (BM25/TF-IDF, phrase, snippet)
    ├── ranker/         — BM25 and TF-IDF scorers
    ├── data/
    │   ├── corpus/     — Bundled corpus JSON (wiki_corpus.json, docs.json)
    │   └── index/      — Persisted index files (auto-generated, gitignored)
    ├── tests/          — pytest unit tests
    ├── tools/          — Corpus-building utilities
    ├── cli.py          — Command-line interface
    └── requirements.txt
```

---

## Quick Start

### 1. Install dependencies

```bash
cd search-engine
pip install -r requirements.txt
```

### 2. Configure Serper (optional but recommended)

Create `search-engine/.env`:

```env
SERPER_API_KEY=your_key_here
```

Get a free key at [serper.dev](https://serper.dev). Without it, all searches fall back to the local BM25 index.

### 3. Build the local index

```bash
cd search-engine
python cli.py index
```

This indexes the bundled 248-document Wikipedia corpus and writes to `data/index/`.

### 4. Start the API server

```bash
cd search-engine
uvicorn api.main:app --reload --port 8000
```

Swagger UI is available at `http://localhost:8000/docs`.

### 5. Open the frontend

Open `index.html` directly in a browser, or serve the `Index/` root with any static file server:

```bash
# Python's built-in server from the Index root
python -m http.server 5500
```

Then visit `http://localhost:5500`.

---

## CLI Reference

All commands run from the `search-engine/` directory.

```bash
# Index the bundled corpus (or a custom one)
python cli.py index
python cli.py index --corpus path/to/corpus.json

# Search with BM25 (default) or TF-IDF
python cli.py search "inverted index ranking"
python cli.py search "machine learning" --tfidf
python cli.py search '"phrase query"'        # exact phrase

# Autocomplete
python cli.py suggest "sea"

# Index statistics
python cli.py stats
```

---

## API Reference

Base URL: `http://localhost:8000`

### Web Search

```
GET /search
```

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `q` | string | required | Search query |
| `top_k` | int | `10` | Results per page (1–50) |
| `ranker` | string | `serper` | `serper` \| `bm25` \| `tfidf` |
| `phrase` | bool | `false` | Enforce phrase matching (local only) |
| `page` | int | `1` | Page number (≥ 1) |

```json
{
  "query": "python web framework",
  "ranker": "serper",
  "total": 10,
  "page": 1,
  "results": [
    {
      "doc_id": 1,
      "url": "https://...",
      "title": "...",
      "snippet": "...",
      "score": 1.0,
      "matched_terms": ["python", "web", "framework"]
    }
  ],
  "answer_box": { "title": "...", "answer": "...", "source": "..." },
  "related_searches": ["django vs flask", "..."]
}
```

### Image Search

```
GET /search/images?q=...&num=10
```

Requires `SERPER_API_KEY`. Returns up to 10 image results with `image_url`, `thumbnail_url`, `title`, `source`, and `link`.

### News Search

```
GET /search/news?q=...&num=10
```

Requires `SERPER_API_KEY`. Returns up to 10 news articles with `title`, `link`, `snippet`, `date`, `source`, and optional `thumbnail_url`.

### Autocomplete

```
GET /suggest?q=...&limit=10
```

Returns up to 30 prefix suggestions ranked by document frequency from the local Trie.

### Index Management

```
POST /index/corpus        — Re-index a corpus JSON file
POST /index/crawl         — Crawl URLs and add to index
```

Crawl request body:
```json
{
  "seed_urls": ["https://example.com"],
  "max_pages": 20,
  "max_depth": 2,
  "delay": 1.0
}
```

### Utility

```
GET /stats    — { total_docs, total_terms, avg_doc_length }
GET /health   — { status: "ok", serper: true|false }
```

---

## Architecture

```
Browser (HTML/JS/CSS)
        │
        │  HTTP (fetch API)
        ▼
FastAPI  (api/main.py)
    ├── Serper.dev  ← primary (requires API key)
    │       └── /search, /images, /news
    └── Local index ← fallback / explicit
            ├── QueryProcessor  (query/processor.py)
            │       ├── BM25Ranker    (ranker/bm25.py)
            │       └── TFIDFRanker   (ranker/tfidf.py)
            ├── Indexer         (indexer/indexer.py)
            ├── Preprocessor    (preprocessing/pipeline.py)
            └── Trie            (autocomplete/trie.py)
```

**Search flow (local):**
1. Raw query → `PreprocessingPipeline` (lowercase → tokenize → stopword removal → lemmatize)
2. Processed tokens looked up in the inverted index
3. Candidate documents scored by BM25 or TF-IDF
4. Top-K documents ranked; snippet extracted via positional term matching
5. Results serialized and returned as JSON

**Search flow (Serper):**
1. Query forwarded as-is to `https://google.serper.dev/search`
2. Organic results, answer box, knowledge graph, and related searches extracted
3. Normalized to the same `SearchResponse` schema as local results

---

## Running Tests

```bash
cd search-engine
pytest tests/ -v
```

Test coverage includes the preprocessor, indexer, BM25/TF-IDF rankers, query processor, and Trie.

---

## Tech Stack

**Backend**

| Library | Version | Purpose |
|---------|---------|---------|
| Python | 3.11+ | Runtime |
| FastAPI | 0.115.5 | REST API framework |
| Uvicorn | 0.32.1 | ASGI server |
| NLTK | 3.9.1 | Tokenization, lemmatization, stopwords |
| BeautifulSoup4 | 4.12.3 | HTML parsing (crawler) |
| httpx | 0.27.2 | Async HTTP client (Serper calls) |
| python-dotenv | 1.0.1 | `.env` loading |
| pytest | 8.3.3 | Unit tests |

**Frontend**

| Technology | Purpose |
|-----------|---------|
| Vanilla HTML/CSS/JS | UI (no build step) |
| React + Babel (CDN) | Star-field tweaks panel |
| Canvas API | Animated star field with mouse gravity |
| `localStorage` | Settings and search history persistence |
| CSS `backdrop-filter` | Frosted-glass overlay on inner pages |

---

## Configuration

All settings live in `search-engine/.env`.

| Variable | Required | Description |
|----------|----------|-------------|
| `SERPER_API_KEY` | No | Serper.dev API key. Without it, the engine defaults to local BM25. |

User-facing settings (engine preference, result count, API base URL) are stored in the browser's `localStorage` under the key `index_settings` and applied on every search.
