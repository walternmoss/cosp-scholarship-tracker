import json
import os
import re
from datetime import datetime, timedelta, timezone
import requests

# Paths relative to repository root
RAW_FILE = os.path.join("data", "raw_publications.json")
CURATED_FILE = os.path.join("data", "curated_publications.json")

# Configuration
LOOKBACK_DAYS = int(os.getenv("LOOKBACK_DAYS", "90"))
OPENALEX_API_KEY = os.getenv("OPENALEX_API_KEY", "").strip()
MAILTO = os.getenv("CONTACT_EMAIL", "admin@collegeofstoicphilosophers.org")

# Targeted Boolean queries for Traditional Stoicism & Lived Philosophy
SEARCH_QUERIES = [
    '("Stoicism" OR "Stoic philosophy") AND ("ethics" OR "physics" OR "logic" OR "virtue" OR "providence")',
    '("Epictetus" OR "Chrysippus" OR "Musonius Rufus" OR "Cleanthes" OR "Zeno of Citium") AND ("Stoic" OR "Stoicism")',
    '("prohairesis" OR "hegemonikon" OR "oikeiosis" OR "kathekon" OR "ataraxia") AND ("Stoic" OR "Stoicism")',
    '("lived philosophy" OR "way of life" OR "spiritual exercises" OR "askesis") AND ("Stoic" OR "Stoicism")',
]

# Filter out non-philosophical false positives
EXCLUDE_TERMS = re.compile(
    r"\b(oncology|chemotherapy|tumor|carcinoma|patients|clinical trial|stock market|portfolio|cardiology)\b",
    re.IGNORECASE,
)

# Rule-based preliminary tagger
TAG_RULES = {
    "Physics & Theology": r"\b(providence|cosmos|cosmology|theology|pneuma|fate|determinism|divine|zeus|nature|logos)\b",
    "Ancient Texts & Figures": r"\b(epictetus|seneca|marcus aurelius|musonius|chrysippus|zeno|cleanthes|hierocles|discourses|enchiridion)\b",
    "Modern Lived Practice": r"\b(lived philosophy|way of life|modern|contemporary|practice|askesis|spiritual exercises|hadot|foucault)\b",
    "Ethics & Psychology": r"\b(virtue|prohairesis|hegemonikon|oikeiosis|passions|emotions|eudaimonia|indifferents)\b",
}


def reconstruct_abstract(inverted_index: dict) -> str:
    """Rebuilds readable abstract text from OpenAlex inverted index."""
    if not inverted_index:
        return ""
    word_positions = []
    for word, positions in inverted_index.items():
        for pos in positions:
            word_positions.append((pos, word))
    word_positions.sort(key=lambda x: x[0])
    return " ".join(word for _, word in word_positions)


def auto_tag(text: str) -> list[str]:
    """Assigns candidate tags based on title and abstract keywords."""
    tags = [
        tag for tag, pattern in TAG_RULES.items()
        if re.search(pattern, text, re.IGNORECASE)
    ]
    return tags or ["General Stoicism"]


def load_json(path: str) -> list[dict]:
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_json(path: str, data: list[dict]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def fetch_openalex_works(since_date: str) -> list[dict]:
    """Queries OpenAlex for recent scholarship across defined search strings."""
    base_url = "https://api.openalex.org/works"
    headers = {"User-Agent": f"CoSP-Literature-Tracker/1.0 (mailto:{MAILTO})"}
    seen_ids = set()
    results = []

    for query in SEARCH_QUERIES:
        params = {
            "search": query,
            "filter": f"from_publication_date:{since_date},type:article|book|book-chapter",
            "sort": "publication_date:desc",
            "per-page": 50,
        }
        if OPENALEX_API_KEY:
            params["api_key"] = OPENALEX_API_KEY

        response = requests.get(base_url, params=params, headers=headers, timeout=25)
        response.raise_for_status()
        data = response.json()

        for work in data.get("results", []):
            oa_id = work.get("id")
            if not oa_id or oa_id in seen_ids:
                continue
            seen_ids.add(oa_id)

            title = work.get("title") or "Untitled"
            abstract = reconstruct_abstract(work.get("abstract_inverted_index"))
            combined_text = f"{title} {abstract}"

            if EXCLUDE_TERMS.search(combined_text):
                continue

            authors = [
                auth.get("author", {}).get("display_name", "")
                for auth in work.get("authorships", [])
                if auth.get("author", {}).get("display_name")
            ]

            primary_loc = work.get("primary_location") or {}
            source = primary_loc.get("source") or {}
            venue = source.get("display_name") or "Unknown Venue"

            oa_info = work.get("open_access") or {}
            best_oa = work.get("best_oa_location") or {}
            full_text_url = (
                best_oa.get("pdf_url")
                or best_oa.get("landing_page_url")
                or oa_info.get("oa_url")
            )

            short_slug = oa_id.rstrip("/").split("/")[-1]

            entry = {
                "id": oa_id,
                "slug": short_slug,
                "doi": work.get("doi"),
                "title": title,
                "authors": authors,
                "publication_date": work.get("publication_date"),
                "venue": venue,
                "is_open_access": bool(oa_info.get("is_oa")),
                "full_text_url": full_text_url,
                "landing_url": work.get("doi") or oa_id,
                "abstract": abstract[:1400] + ("..." if len(abstract) > 1400 else ""),
                "tags": auto_tag(combined_text),
                "curator_note": "",
                "date_discovered": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            }
            results.append(entry)

    return results


def update_database() -> None:
    since_date = (datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)).strftime("%Y-%m-%d")

    raw_existing = load_json(RAW_FILE)
    curated_existing = load_json(CURATED_FILE)

    known_ids = {item["id"] for item in raw_existing} | {item["id"] for item in curated_existing}
    fetched = fetch_openalex_works(since_date)
    new_items = [item for item in fetched if item["id"] not in known_ids]

    if new_items:
        updated = new_items + raw_existing
        save_json(RAW_FILE, updated)
        print(f"Added {len(new_items)} new publications. Total raw tracked: {len(updated)}.")
    else:
        print("No new publications found in this window.")


if __name__ == "__main__":
    update_database()
