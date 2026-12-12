import json
import os
import re

RAW_FILE = os.path.join("data", "raw_publications.json")
CURATED_FILE = os.path.join("data", "curated_publications.json")


def load_json(path: str) -> list[dict]:
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def save_json(path: str, data: list[dict]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def promote_checked_items() -> None:
    issue_body = os.getenv("ISSUE_BODY", "")
    if not issue_body:
        print("No ISSUE_BODY provided.")
        return

    checked_slugs = set(re.findall(r"-\s*\[[xX]\]\s*\[([A-Za-z0-9]+)\]", issue_body))
    if not checked_slugs:
        print("No checked items found in issue.")
        return

    raw_items = load_json(RAW_FILE)
    curated_items = load_json(CURATED_FILE)
    curated_ids = {item["id"] for item in curated_items}

    promoted = []
    for item in raw_items:
        if item.get("slug") in checked_slugs and item["id"] not in curated_ids:
            promoted.append(item)

    if promoted:
        save_json(CURATED_FILE, promoted + curated_items)
        print(f"Promoted {len(promoted)} item(s) to curated_publications.json.")
    else:
        print("No new items promoted.")


if __name__ == "__main__":
    promote_checked_items()
