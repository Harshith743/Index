"""Retry fetching articles that failed due to rate limiting."""
import json
import sys
import time
import requests
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

OUTPUT = ROOT / "data" / "corpus" / "wiki_corpus.json"
WIKI_API = "https://en.wikipedia.org/w/api.php"

RETRY = [
    # Still missing from corpus
    "Mental health", "Surgery", "Pharmacology", "Epidemiology", "Nutrition",
    "Association football", "Basketball", "Cricket", "Tennis",
    "Olympic Games", "Chess", "Baseball",
    "Renewable energy", "Solar energy", "Wind power", "Electric vehicle",
    "Space colonization", "Biotechnology", "Genetic engineering",
    "Social media", "Education",
    "Albert Einstein", "Isaac Newton",
    "Carl Sagan", "Richard Feynman",
    "Hip hop music", "Film", "Cybersecurity",
    "Age of Exploration",
]


def main():
    existing = json.loads(OUTPUT.read_text(encoding="utf-8"))
    next_id = max(d["id"] for d in existing) + 1
    print(f"Retrying {len(RETRY)} articles with 3s delay...")

    session = requests.Session()
    session.headers.update({"User-Agent": "MiniSearchEngine/1.0 (educational project)"})
    added = 0

    for i, title in enumerate(RETRY, 1):
        time.sleep(3.0)
        params = {
            "action": "query", "prop": "extracts|info",
            "exintro": True, "explaintext": True,
            "inprop": "url", "format": "json", "titles": title,
        }
        try:
            r = session.get(WIKI_API, params=params, timeout=15)
            r.raise_for_status()
            pages = r.json().get("query", {}).get("pages", {})
            found = False
            for page in pages.values():
                extract = page.get("extract", "").strip()
                if "missing" in page or len(extract) < 50:
                    break
                ptitle = page.get("title", title)
                purl   = page.get("fullurl", f"https://en.wikipedia.org/wiki/{title}")
                existing.append({"id": next_id, "title": ptitle, "url": purl, "text": extract})
                next_id += 1
                added += 1
                found = True
                print(f"  [{i:>2}/{len(RETRY)}] + {ptitle} ({len(extract)} chars)")
            if not found:
                print(f"  [{i:>2}/{len(RETRY)}] - {title} (skipped)")
        except Exception as e:
            print(f"  [{i:>2}/{len(RETRY)}] error {title}: {e}")

    OUTPUT.write_text(json.dumps(existing, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nAdded {added}. Total corpus: {len(existing)} articles.")


if __name__ == "__main__":
    main()
