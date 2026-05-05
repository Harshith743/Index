"""Fetch Wikipedia article extracts and build a large corpus.

Uses the MediaWiki API (action=query&prop=extracts) in batches of 20,
which returns full intro-section plain text for each article.

Usage:
  python tools/build_corpus.py
  python tools/build_corpus.py --limit 50   # first 50 articles only
"""

import json
import sys
import time
import argparse
from pathlib import Path

import requests

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

OUTPUT = ROOT / "data" / "corpus" / "wiki_corpus.json"

TOPICS = [
    # Science -- Physics
    "Physics", "Quantum mechanics", "General relativity", "Special relativity",
    "Thermodynamics", "Electromagnetism", "Nuclear physics", "Particle physics",
    "Optics", "Acoustics", "Classical mechanics", "Fluid dynamics",
    # Science -- Chemistry
    "Chemistry", "Organic chemistry", "Inorganic chemistry", "Periodic table",
    "Chemical bond", "Thermochemistry", "Electrochemistry", "Biochemistry",
    # Science -- Biology
    "Biology", "Cell biology", "DNA", "Evolution", "Genetics",
    "Ecology", "Photosynthesis", "Human brain", "Immune system",
    "Nervous system", "Metabolism", "Protein", "Virus", "Bacteria",
    "Animal", "Plant", "Fungi",
    # Science -- Astronomy
    "Astronomy", "Solar System", "Sun", "Moon", "Mars", "Jupiter", "Saturn",
    "Black hole", "Neutron star", "Galaxy", "Milky Way", "Big Bang",
    "Exoplanet", "Space exploration", "International Space Station",
    # Science -- Earth
    "Earth", "Geology", "Climate change", "Atmosphere of Earth",
    "Ocean", "Earthquake", "Volcano", "Plate tectonics", "Water cycle",
    "Biodiversity", "Rainforest", "Desert", "Arctic",
    # Mathematics
    "Mathematics", "Calculus", "Linear algebra", "Statistics",
    "Probability", "Number theory", "Geometry", "Topology",
    "Graph theory", "Set theory", "Differential equation",
    "Prime number", "Pi", "Fibonacci number", "Chaos theory",
    # Computer Science
    "Computer science", "Algorithm", "Data structure", "Operating system",
    "Computer network", "Internet", "World Wide Web", "HTTP",
    "Encryption", "Artificial intelligence", "Deep learning",
    "Neural network", "Computer vision", "Natural language processing",
    "Database", "SQL", "Cloud computing", "Blockchain",
    "Compiler", "Linux", "Git", "Open-source software",
    "Cybersecurity", "Quantum computing",
    # Programming Languages
    "Python programming language", "JavaScript", "Java programming language",
    "C programming language", "C++", "Rust programming language",
    "Go programming language", "TypeScript",
    # History
    "Ancient Egypt", "Ancient Greece", "Ancient Rome",
    "Middle Ages", "Renaissance", "Industrial Revolution",
    "World War I", "World War II", "Cold War", "French Revolution",
    "American Revolution", "Roman Empire", "Byzantine Empire",
    "Mongol Empire", "British Empire", "Colonialism",
    "Age of Exploration", "Age of Enlightenment", "Great Depression",
    # Geography
    "Africa", "Asia", "Europe", "North America", "South America", "Australia",
    "Amazon River", "Nile", "Himalayas", "Alps", "Sahara",
    "Pacific Ocean", "Atlantic Ocean", "Mediterranean Sea",
    "United States", "China", "India", "Brazil", "Russia",
    "United Kingdom", "Germany", "France", "Japan",
    # Economics
    "Economics", "Macroeconomics", "Microeconomics", "Capitalism",
    "Gross domestic product", "Inflation", "Supply and demand",
    "Stock market", "Cryptocurrency", "Globalization", "International trade",
    "Entrepreneurship", "Marketing", "Finance",
    # Philosophy & Social
    "Philosophy", "Ethics", "Logic", "Epistemology", "Metaphysics",
    "Psychology", "Cognitive science", "Sociology", "Anthropology",
    "Political science", "Democracy", "Human rights", "Law",
    # Arts & Culture
    "Music", "Classical music", "Jazz", "Rock music", "Hip hop music",
    "Painting", "Sculpture", "Photography", "Cinema",
    "Literature", "Novel", "Poetry", "William Shakespeare", "Theatre",
    "Architecture", "Fashion",
    # Medicine
    "Medicine", "Anatomy", "Vaccine", "Antibiotic", "Cancer",
    "Heart", "Lung", "Diabetes", "Mental health", "Surgery",
    "Pharmacology", "Epidemiology", "Nutrition",
    # Sports
    "Association football", "Basketball", "Cricket", "Tennis",
    "Olympic Games", "Swimming", "Athletics", "Chess", "Baseball",
    # Technology & Future
    "Artificial general intelligence", "Renewable energy", "Solar energy",
    "Wind power", "Electric vehicle", "Space colonization",
    "Biotechnology", "Genetic engineering", "Social media", "Education",
    # Famous Scientists & Thinkers
    "Albert Einstein", "Isaac Newton", "Charles Darwin", "Marie Curie",
    "Nikola Tesla", "Alan Turing", "Stephen Hawking",
    "Leonardo da Vinci", "Aristotle", "Plato", "Socrates",
    "Galileo Galilei", "Carl Sagan", "Richard Feynman",
]

WIKI_API  = "https://en.wikipedia.org/w/api.php"
WIKI_PAGE = "https://en.wikipedia.org/wiki/{}"
BATCH_SIZE = 20


def fetch_batch(titles: list, session: requests.Session) -> dict:
    """Fetch full intro-section text for up to BATCH_SIZE titles."""
    params = {
        "action":      "query",
        "prop":        "extracts|info",
        "exintro":     True,
        "explaintext": True,
        "inprop":      "url",
        "format":      "json",
        "titles":      "|".join(titles),
    }
    try:
        r = session.get(WIKI_API, params=params, timeout=15)
        r.raise_for_status()
        pages = r.json().get("query", {}).get("pages", {})
        results = {}
        for page in pages.values():
            if "missing" in page:
                continue
            extract = page.get("extract", "").strip()
            if len(extract) < 50:
                continue
            title = page.get("title", "")
            url   = page.get("fullurl") or WIKI_PAGE.format(
                requests.utils.quote(title.replace(" ", "_"))
            )
            results[title.lower()] = {"title": title, "url": url, "text": extract}
        return results
    except Exception as e:
        print(f"  [batch error] {e}")
        return {}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0,   help="Max articles (0=all)")
    parser.add_argument("--delay", type=float, default=0.3, help="Seconds between batches")
    args = parser.parse_args()

    topics = TOPICS[:args.limit] if args.limit else TOPICS
    # Deduplicate while preserving order
    seen = set(); topics = [t for t in topics if not (t in seen or seen.add(t))]
    print(f"Fetching {len(topics)} Wikipedia articles in batches of {BATCH_SIZE}...")

    session = requests.Session()
    session.headers.update({"User-Agent": "MiniSearchEngine/1.0 (educational project)"})

    docs = []
    failed = []
    doc_id = 1

    batches = [topics[i:i+BATCH_SIZE] for i in range(0, len(topics), BATCH_SIZE)]

    for b_idx, batch in enumerate(batches):
        print(f"  Batch {b_idx+1}/{len(batches)}...", flush=True)
        results = fetch_batch(batch, session)

        for title in batch:
            match = results.get(title.lower())
            if match:
                match["id"] = doc_id
                docs.append(match)
                doc_id += 1
                print(f"    + {match['title']} ({len(match['text'])} chars)")
            else:
                failed.append(title)
                print(f"    - {title} (not found / too short)")

        if b_idx < len(batches) - 1:
            time.sleep(args.delay)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(docs, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nSaved {len(docs)} articles to {OUTPUT}")
    if failed:
        short = ', '.join(failed[:10]) + ('...' if len(failed) > 10 else '')
        print(f"Skipped ({len(failed)}): {short}")


if __name__ == "__main__":
    main()
