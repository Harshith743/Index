# Mini Search Engine

A full-stack search engine implementing the complete pipeline:
**document ingestion → preprocessing → inverted index → BM25/TF-IDF ranking → query processing → REST API**

## Features

- **BM25 + TF-IDF ranking** — both scorers, switchable per query
- **Phrase search** — `"machine learning"` matches only consecutive terms
- **Snippet extraction** — best passage highlighted with `<mark>` tags
- **Autocomplete** — Trie-based prefix suggestions ranked by document frequency
- **Web crawler** — BFS crawler with robots.txt compliance and duplicate detection
- **FastAPI** — REST API with Swagger docs at `/docs`, CORS enabled for UI integration

## Quick Start

```bash
pip install -r requirements.txt

# Index the bundled 20-document corpus
python cli.py index

# Search
python cli.py search "inverted index ranking"
python cli.py search '"machine learning"'   # phrase search

# Autocomplete
python cli.py suggest "sea"

# Stats
python cli.py stats

# Run the API server
uvicorn api.main:app --reload --port 8000
# → http://localhost:8000/docs  (Swagger UI)
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/search?q=...&top_k=10&ranker=bm25&phrase=false` | Search |
| GET | `/suggest?q=...&limit=10` | Autocomplete |
| GET | `/stats` | Index statistics |
| GET | `/health` | Health check |
| POST | `/index/corpus` | Re-index corpus JSON |
| POST | `/index/crawl` | Crawl URLs and index |

## Project Structure

```
search-engine/
├── crawler/          — BFS web crawler (robots.txt, dedup)
├── preprocessing/    — tokenize, stopwords, lemmatize
├── indexer/          — inverted index with TF + positions
├── ranker/           — BM25 and TF-IDF scorers
├── query/            — query processor (phrase, snippet, ranking)
├── autocomplete/     — Trie for prefix suggestions
├── api/              — FastAPI REST API
├── data/
│   ├── corpus/       — bundled 20-doc sample corpus
│   └── index/        — persisted index files (auto-generated)
├── tests/            — pytest unit tests
├── cli.py            — command-line interface
└── requirements.txt
```

## Running Tests

```bash
pytest tests/ -v
```

## Crawling New Content

```bash
# Via API (POST /index/crawl)
curl -X POST http://localhost:8000/index/crawl \
  -H "Content-Type: application/json" \
  -d '{"seed_urls": ["https://example.com"], "max_pages": 20}'
```

## Tech Stack

- **Python 3.11+**, **FastAPI**, **Uvicorn**
- **NLTK** — tokenization, lemmatization, stopwords
- **BeautifulSoup4** — HTML parsing for crawler
- **JSON** — index persistence (human-readable)
- **pytest** — unit tests
