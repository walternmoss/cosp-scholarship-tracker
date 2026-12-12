# College of Stoic Philosophers — Emerging Scholarship Tracker

A zero-cost, automated scholarly literature tracker built for **GitHub Pages** and **GitHub Actions**. It scans academic literature for new publications on **Traditional Stoicism** and **Stoicism as an integrated lived philosophy**, alerts administrators when candidates appear, provides a one-click curation workflow, and hosts topic-tagged reading lists with per-paper discussion threads.

---

## Repository Structure

```text
cosp-scholarship-tracker/
├── index.html                              # Static front end (Curated vs. Raw Dump, tag filters, Giscus threads)
├── requirements.txt                        # Python dependencies (requests)
├── data/
│   ├── curated_publications.json           # Vetted publications shown in the "Curated Reading Room"
│   └── raw_publications.json               # Automated discovery firehose ("Raw Dump")
├── scripts/
│   ├── fetch_stoic_scholarship.py          # Queries OpenAlex API, filters noise, assigns initial tags
│   └── curate_from_issue.py                # Promotes checked papers from a GitHub Issue into curated JSON
└── .github/workflows/
    ├── weekly_scan.yml                     # Runs every Monday, updates raw JSON, opens an Alert Issue
    └── curate_on_close.yml                 # Automatically publishes checked papers when the Issue is closed
```

---

## Step-by-Step Deployment Guide

### 1. Create the GitHub Repository
1. Create a new **public** repository on GitHub (for example, `cosp-scholarship-tracker`).
2. Unzip this folder and push all files to the `main` branch:
   ```bash
   git init
   git add .
   git commit -m "Initial scholarship tracker setup"
   git branch -M main
   git remote add origin https://github.com/<YOUR-USERNAME>/cosp-scholarship-tracker.git
   git push -u origin main
   ```

### 2. Enable GitHub Pages (Hosting the Webpage)
1. In your GitHub repository, go to **Settings → Pages**.
2. Under **Build and deployment → Source**, select **Deploy from a branch**.
3. Choose the **`main`** branch and **`/ (root)`** folder, then click **Save**.
4. Your live webpage will appear at `https://<YOUR-USERNAME>.github.io/cosp-scholarship-tracker/` within 1–2 minutes.

### 3. Add a Free OpenAlex API Key (Recommended)
OpenAlex provides a free API key tier for automated queries:
1. Obtain a free API key from your OpenAlex account settings.
2. In your GitHub repository, go to **Settings → Secrets and variables → Actions**.
3. Click **New repository secret**, name it `OPENALEX_API_KEY`, and paste your key.
4. *(Optional)* Add a second secret named `CONTACT_EMAIL` with the administrator's email address for the OpenAlex User-Agent header.

### 4. Enable Email Alerts & Automated Weekly Scans
1. Go to the **Actions** tab in your repository and ensure workflows are enabled.
2. Create a label named `curation-queue` under **Issues → Labels** (GitHub will also auto-create it on first run).
3. To receive email alerts whenever new papers are found:
   * Have the administrator click **Watch → Custom → Issues** at the top right of the GitHub repository.
   * Every Monday morning (or whenever you click **Run workflow** manually in the **Actions** tab), the script scans OpenAlex, commits new hits to `data/raw_publications.json`, and opens a GitHub Issue—triggering an instant email notification to watching administrators.

### 5. Enable Per-Paper Discussion Threads (Giscus)
1. In your GitHub repository, go to **Settings → General → Features** and check **Discussions**.
2. Install the **Giscus** GitHub App on your repository.
3. Visit **giscus.app**, enter `<YOUR-USERNAME>/cosp-scholarship-tracker`, select **Announcements** as the Discussion Category, and copy your `data-repo-id` and `data-category-id`.
4. Open `index.html`, find `GISCUS_CONFIG` near the top of the `<script>` tag, paste your `repo`, `repoId`, and `categoryId`, and set `enabled: true`.

---

## Day-to-Day Usage & Curation Workflow

### Running Locally (To Seed Initial Data)
To populate the tracker with the past 90 days of scholarship right away:
```bash
pip install -r requirements.txt
export OPENALEX_API_KEY="your_key_here"   # Optional if testing low volume
python scripts/fetch_stoic_scholarship.py
```
Commit and push the updated `data/raw_publications.json` file.

### Curating New Papers (Zero-Code Admin Workflow)
1. When the weekly scan finds new candidates, GitHub opens an issue titled **`Scholarship Alert: X new candidate(s)`** and emails the administrator.
2. The administrator opens the issue, checks the `[ ]` boxes (`[x]`) next to papers appropriate for the College's focus on Traditional Stoicism and lived philosophy, and clicks **Close issue**.
3. The `curate_on_close.yml` GitHub Action automatically copies the checked entries into `data/curated_publications.json`, making them appear immediately on the **Curated Reading Room** tab.
4. To add a custom `"curator_note"` or refine topic tags on a curated paper, edit `data/curated_publications.json` directly in GitHub's web editor.

### Customizing Search Queries & Tags
Edit `SEARCH_QUERIES`, `EXCLUDE_TERMS`, and `TAG_RULES` at the top of `scripts/fetch_stoic_scholarship.py` to tune keyword sensitivity or add new topic categories.
