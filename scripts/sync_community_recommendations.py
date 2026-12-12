import json
import os
import re
import requests

RAW_FILE = os.path.join("data", "raw_publications.json")
REPO_OWNER = os.getenv("REPO_OWNER", "walternmoss")
REPO_NAME = os.getenv("REPO_NAME", "cosp-scholarship-tracker")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
MIN_COMMENTS = int(os.getenv("MIN_COMMENTS", "2"))

GRAPHQL_QUERY = """
query($owner: String!, $name: String!, $after: String) {
  repository(owner: $owner, name: $name) {
    discussions(first: 100, after: $after) {
      pageInfo {
        hasNextPage
        endCursor
      }
      nodes {
        title
        comments {
          totalCount
        }
      }
    }
  }
}
"""

SLUG_PATTERN = re.compile(r"^Paper Discussion:\s*([A-Za-z0-9]+)\s*-")


def fetch_discussion_counts() -> dict[str, int]:
    """Returns a mapping of publication slug -> total discussion comment count."""
    if not GITHUB_TOKEN:
        raise RuntimeError("GITHUB_TOKEN environment variable is required.")

    headers = {
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "Content-Type": "application/json",
    }
    counts: dict[str, int] = {}
    after = None

    while True:
        payload = {
            "query": GRAPHQL_QUERY,
            "variables": {"owner": REPO_OWNER, "name": REPO_NAME, "after": after},
        }
        resp = requests.post("https://api.github.com/graphql", json=payload, headers=headers, timeout=25)
        resp.raise_for_status()
        body = resp.json()

        if "errors" in body:
            raise RuntimeError(f"GitHub GraphQL error: {body['errors']}")

        disc_conn = body["data"]["repository"]["discussions"]
        for node in disc_conn["nodes"]:
            title = node.get("title") or ""
            match = SLUG_PATTERN.match(title)
            if match:
                slug = match.group(1)
                total = (node.get("comments") or {}).get("totalCount", 0)
                counts[slug] = counts.get(slug, 0) + total

        page_info = disc_conn["pageInfo"]
        if page_info["hasNextPage"]:
            after = page_info["endCursor"]
        else:
            break

    return counts


def sync_recommendations() -> None:
    if not os.path.exists(RAW_FILE):
        print("No raw_publications.json found.")
        return

    with open(RAW_FILE, "r", encoding="utf-8") as f:
        items = json.load(f)

    counts = fetch_discussion_counts()
    changed = False

    for item in items:
        slug = item.get("slug", "")
        c_count = counts.get(slug, 0)
        recommended = c_count >= MIN_COMMENTS

        if item.get("discussion_count") != c_count or item.get("community_recommended") != recommended:
            item["discussion_count"] = c_count
            item["community_recommended"] = recommended
            changed = True

    if changed:
        with open(RAW_FILE, "w", encoding="utf-8") as f:
            json.dump(items, f, indent=2, ensure_ascii=False)
        print("Updated community recommendations in raw_publications.json.")
    else:
        print("No recommendation changes detected.")


if __name__ == "__main__":
    sync_recommendations()