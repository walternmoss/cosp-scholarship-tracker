import json
import os
import re
from datetime import datetime, timedelta, timezone
import requests

RAW_FILE = os.path.join("data", "raw_publications.json")
LOOKBACK_DAYS = int(os.getenv("LOOKBACK_DAYS", "90"))
OPENALEX_API_KEY = os.getenv("OPENALEX_API_KEY", "").strip()
MAILTO = os.getenv("CONTACT_EMAIL", "admin@collegeofstoicphilosophers.org")

# Focused queries searched ONLY in title & abstract
SEARCH_QUERIES = [
    '"Stoicism" OR "Stoic philosophy" OR "Stoic ethics" OR "Stoic physics" OR "Stoic logic"',
    '"Epictetus" OR "Chrysippus" OR "Musonius Rufus" OR "Cleanthes" OR "Zeno of Citium"',
    '"prohairesis" OR "hegemonikon" OR "oikeiosis" OR "kathekon" OR "apatheia"',
    '("Marcus Aurelius" OR "Seneca") AND ("Stoic" OR "Stoicism" OR "virtue" OR "providence" OR "cosmology" OR "askesis")',
]

# Hard gate checked ONLY against Title + Abstract (never noisy auto-keywords)
REQUIRED_STOIC_ANCHOR = re.compile(
    r"\b(stoic|stoicism|stoics|epictetus|epictetan|chrysippus|musonius|cleanthes|"
    r"zeno of citium|prohairesis|hegemonikon|oikeiosis|kathekon|apatheia|ataraxia|enchiridion)\b",
    re.IGNORECASE,
)

# Exclude clinical, biomedical, and pop-media noise while keeping psychology, physics, music & art
EXCLUDE_TERMS = re.compile(
    r"\b(oncology|chemotherapy|tumor|carcinoma|patients|clinical trial|stock market|"
    r"portfolio|cardiology|dental|dentist|dentists|hospital|hospitals|nursing|surgery|"
    r"medical journal|dracula|vampire|superhero|seneca valley)\b",
    re.IGNORECASE,
)

TAG_RULES = {
    "Physics & Cosmology": r"\b(providence|cosmos|cosmology|theology|pneuma|fate|determinism|divine|zeus|logos|physics|quantum|entropy|time)\b",
    "Ancient Texts & Figures": r"\b(epictetus|seneca|marcus aurelius|musonius|chrysippus|zeno|cleanthes|hierocles|discourses|enchiridion)\b",
    "Modern Lived Practice": r"\b(lived philosophy|way of life|askesis|spiritual exercises|hadot|modern stoicism|contemporary stoicism|daily practice)\b",
    "Ethics & Psychology": r"\b(virtue|prohairesis|hegemonikon|oikeiosis|passions|emotions|eudaimonia|indifferents|kathekon|psychology|cognition|resilience|well-being)\b",
    "Arts, Music & Literature": r"\b(music|musical|composition|art|visual art|painting|sculpture|aesthetics|literature|literary|poetry|drama|theatre|theater|film|reception)\b",
}


def reconstruct_abstract(inverted_index: dict) -> str:
    if not inverted_index:
        return ""
    word_positions = []
    for word, positions in inverted_index.items():
        for pos in positions:
            word_positions.append((pos, word))
    word_positions.sort(key=lambda x: x[0])
    return " ".join(word for _, word in word_positions)


def auto_tag(text: str) -> list[str]:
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
    base_url = "https://api.openalex.org/works"
    headers = {"User-Agent": f"CoSP-Literature-Tracker/1.0 (mailto:{MAILTO})", "Accept-Encoding": "gzip, deflate"}
    seen_ids = set()
    results = []

    for query in SEARCH_QUERIES:
        filter_str = (
            f"title_abstract_keywords.search:{query},"
            f"from_publication_date:{since_date},"
            f"type:article|book|book-chapter"
        )
        params = {
            "filter": filter_str,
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
            primary_loc = work.get("primary_location") or {}
            source = primary_loc.get("source") or {}
            venue = source.get("display_name") or "Unknown Venue"

            title_abstract = f"{title} {abstract}"
            full_check = f"{title_abstract} {venue}"

            if not REQUIRED_STOIC_ANCHOR.search(title_abstract):
                continue

            if EXCLUDE_TERMS.search(full_check):
                continue

            authors = [
                auth.get("author", {}).get("display_name", "")
                for auth in work.get("authorships", [])
                if auth.get("author", {}).get("display_name")
            ]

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
                "tags": auto_tag(title_abstract),
                "discussion_count": 0,
                "community_recommended": False,
                "date_discovered": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            }
            results.append(entry)

    return results


def update_database() -> None:
    since_date = (datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)).strftime("%Y-%m-%d")
    raw_existing = load_json(RAW_FILE)
    known_ids = {item["id"] for item in raw_existing}
    fetched = fetch_openalex_works(since_date)
    new_items = [item for item in fetched if item["id"] not in known_ids]

    if new_items:
        updated = new_items + raw_existing
        save_json(RAW_FILE, updated)
        print(f"Added {len(new_items)} new publications. Total tracked: {len(updated)}.")
    else:
        print("No new publications found in this window.")


if __name__ == "__main__":
    update_database()
