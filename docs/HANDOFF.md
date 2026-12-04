# Columbia Library Data Graph — Handoff Runbook

**Author:** Ayon Roy  
**Date:** December 2026  
**Purpose:** Operational and architectural handoff so an incoming student can run, update, validate, and continue building the **Columbia Library Data Graph** platform without prior context.

This project adapts the agentic Knowledge Graph (KG) patterns from **AutoClimDS** to solve data fragmentation across Columbia University Libraries (**CLIO**, **Redivis / Columbia Data Platform**, **Springshare Libguides**, and **open-source datasets**).

---

## 1. Quick Start: Run the Platform Locally

### Prerequisites
* **Python 3.11** (tested on 3.11.9 locally and 3.11-slim in Docker/CI)
* Note: `requirements.txt` currently omits `sentence-transformers` and `redivis` (see [Known Issues](#6-known-issues--half-finished-work)). Install them explicitly when setting up a fresh local environment:
  ```bash
  pip install -r requirements.txt
  pip install sentence-transformers redivis
  ```
* Optional environment configuration: copy `.env.example` to `.env` and fill in tokens (`REDIVIS_API_TOKEN`, `NEPTUNE_ENDPOINT`, `HF_TOKEN`).

### Start the App & Verify
```bash
# 1. Start the Flask web server + Knowledge Graph API (port 5000)
python app.py

# 2. Run the unit test suite (in another terminal)
python -m unittest tests/test_graph_rag.py
```
Open **[http://localhost:5000](http://localhost:5000)** in a browser.
* The first search or startup check downloads/loads `BAAI/bge-small-en-v1.5` from Hugging Face (cached locally thereafter).
* A Docker setup (`Dockerfile`, `docker-compose.yml`) and live AWS App Runner deployment guide (`docs/aws_deployment_guide.md`, URL `https://bwjbnvzhui.us-east-1.awsapprunner.com`) are also included—keep in mind the Docker build caveat in Section 6 before rebuilding containers.

---

## 2. Columbia Libraries Knowledge Graph

### Design Shift from AutoClimDS
In the original AutoClimDS concept, discovery relied heavily on rigid graph/keyword lookups that broke when researchers phrased concepts differently from catalog metadata. For Columbia Libraries, we replaced brittle pure-graph traversal with **Hybrid GraphRAG**:
1. **Dense Semantic Vectors (`BAAI/bge-small-en-v1.5`):** Encodes dataset and Libguide descriptions into 384-dimensional vectors using the BGE retrieval prefix (`"Represent this sentence for searching relevant passages: "`). For example, searching *"medical bio-stats"* surfaces Rafael A. Irizarry's R books inside the Medical Campus Data Analysis Tools Libguide.
2. **Lexical Keyword Boost:** Combines semantic similarity with exact token overlap (`+0.08` per title match, `+0.04` per description match, capped at `+0.25`) so specific acronyms/years (e.g., `"965DataGate"`, `"India voter data 2024"`, `"IPUMS 1850"`) always rank cleanly.
3. **Graph Relationship Schema (`docs/ontology.md`):** Links `Dataset`, `Libguide`, `Platform`, `SubjectSpecialist`, and `AcademicProgram` nodes for D3 visualization and OpenCypher traversal.

### Data Sources Currently Included (`data/mock_graph_nodes.json`)
The catalog currently holds **14 datasets** and **8 Libguides** across four platforms. *(Note: All catalog text today comes from curated Python dictionaries in `src/ingest_metadata.py` and `src/redivis_connector.py` rather than live CLIO/Springshare scraping—see Section 4 & Section 6.)*

| Source / Platform | Items | Examples | Live API vs. Curated Mock |
| :--- | :--- | :--- | :--- |
| **CLIO Catalog (`965DataGate`)** | 3 datasets | Numeric Data Collection, Public Opinion Poll Data Collection, Licensed Election Data Collection | **Curated mock** reflecting real CLIO `965DataGate` holdings (migrating to Redivis). |
| **Redivis (Columbia Data Platform)** | 6 datasets | **Restricted:** HCUP, L2 Voter Data, IPUMS Full Count Census (1790–1950). **Licensed:** CIESIN Data of the Earth, Geospatial (Eric), Textual/Linguistics (Moacir). | **Auth check only + curated payload** (`redivis.current_user()` runs if token is set, then returns `_mock_redivis_api_payload()`). |
| **Open Source Repositories** | 2 datasets | Election Commission of India (ECI) & Lok Sabha 2024, NASA Earth Science & Climate | **Curated mock** representing open datasets absent from CLIO. |
| **CLIO AI Enhanced Repository** | 3 datasets | Amazon Rainforest Biodiversity, Great Barrier Reef Chemistry, Multilingual Global Academic Literature | **Demo/AI CoP mock** datasets for cross-lingual and RLHF testing. |
| **Springshare Libguides / Subject Guides** | 8 Libguides | International Data Guide (SIPA MPA-ESP), Data Analysis Tools Guide (Medical Campus R), Numeric Data, Public Opinion Poll, Election Data, Data for Research, Business Data, Math & Statistics | **Curated mock** summaries + real Columbia Libguide URLs. |

### How Restricted Datasets Are Represented & Routed
Standard CLIO searches exclude restricted faculty-funded datasets hosted on Redivis (`HCUP`, `L2 Voter Data`, `IPUMS 1790-1950`). In our schema (`data/mock_graph_nodes.json` & `docs/ontology.md`), each restricted dataset is tagged with:
* `"access_level": "Restricted"` *(distinct from `"Columbia-Licensed"` and `"Open Access"`)*
* `"platform": "Redivis (Columbia Data Platform)"`
* `"manager"`: Named data custodian(s) responsible for access approvals
* `"url"`: Direct workspace/portal link on `columbia.redivis.com` or provider
* `"project_permissions"`: List of DUA / authorization gates (e.g., `["Restricted Access", "DUA Required", "Jeremiah Custodian Approval"]`, `["CPRC Approval Required", "Restricted Microdata DUA"]`)
* Graph edges exported to OpenCypher: `(Dataset)-[:HOSTED_ON]->(Platform)` and `(Dataset)-[:MANAGED_BY]->(SubjectSpecialist)`.

When a query matches a `"Restricted"` dataset, the UI (`static/app.js`) and Python CLI agents (`src/library_agent.py`, `src/graph_rag_agent.py`) suppress normal "just log in" messaging and render a **Restricted Access Alert** telling the student:
1. This dataset is excluded from default CLIO catalog search.
2. Click **Request Access on Redivis ↗** and log in with their Columbia UNI.
3. Submit a Data Use Agreement (DUA) to the named custodian (`manager`).

### Contacts at Columbia Libraries & Campus Custodians
Named contacts currently embedded in the graph metadata (`src/ingest_metadata.py` & `src/redivis_connector.py`):

| Contact / Unit | Role / Datasets Covered | Notes for Incoming Student |
| :--- | :--- | :--- |
| **Jeremiah** | **HCUP** (`cdp_hcup`), co-custodian for **L2 Voter Data** (`cdp_l2_voter`) & **IPUMS Census** (`cdp_ipums_census`) | Primary Redivis / RDS custodian for restricted Morningside & Medical campus microdata. |
| **Ashley (CPRC / CUIT)** | Co-custodian for **L2 Micro-Level Election Voter Data** (`cdp_l2_voter`) & **IPUMS Restricted US Census** (`cdp_ipums_census`) | Columbia Population Research Center (CPRC) / CUIT data engineer review. |
| **Eric** | **Licensed Geospatial & Spatial Analytics Datasets** (`cdp_geospatial_eric`) | Spatial layers & GIS boundaries migrated to Redivis CDP. |
| **Moacir** | **Textual & Computational Linguistics Corpus** (`cdp_text_moacir`) | Digital humanities & text mining corpora migrated to Redivis CDP. |
| **RDS Librarian & CIESIN** | `965DataGate` numeric/poll/election collections & **Columbia CIESIN Data Catalog** (`dataset_ciesin_earth`) | General Research Data Services queue + SIPA MPA-ESP Earth data. |
| **Subject Libraries (Unit-level)** | South Asian Studies & Political Science RDS (`open_india_election`), Environmental Science (`open_amazon_biodiversity`), Chemistry & Earth Sciences (`open_barrier_reef`), Global Studies & CUIT AI (`clio_multilingual_global`) | Currently stored as unit names only. |

> **Action item:** `docs/ontology.md` defines `email` and `role` on `SubjectSpecialist` nodes, but email addresses are not populated in `mock_graph_nodes.json` yet. Confirm current `@columbia.edu` emails with the PI / RDS before enabling automated email routing or production launch.

---

## 3. RLHF Re-Ranking (Feedback Loop)

### How Feedback Is Collected Today
Every **Top Match** search result card (`static/app.js`) displays `👍 Helpful (N)` and `👎` buttons. Clicking either sends a `POST /api/feedback` request:
```json
{ "id": "cdp_l2_voter", "vote": "upvote" }
```
The backend (`app.py`, lines 214–233) looks up that `id` inside `datasets` in `data/mock_graph_nodes.json`, increments `upvotes` or `downvotes`, and immediately saves `data/mock_graph_nodes.json` back to disk. There is no offline training wait—the very next search reflects the vote ("1-second feedback loop").

### How Feedback Affects Ranking Today
Inside `compute_hybrid_score()` (`app.py`, lines 125–140), every item's score combines three signals:
```python
kw_boost = min((title_matches * 0.08) + (desc_matches * 0.04), 0.25)
fb_boost = min(0.04, max(-0.04, (upvotes - downvotes) * 0.003))
adjusted_score = min(0.999, round(sem_score + kw_boost + fb_boost, 4))
```
**Why the `±0.04` Safety Cap exists:** In an earlier AutoClimDS-style prototype, unbounded upvotes caused a heavily upvoted dataset (*Amazon Rainforest*) to outrank everything else even on unrelated queries like *"India voter data 2024"*. Clamping `fb_boost` to `[-0.04, +0.04]` ensures human feedback acts strictly as a **tie-breaker** between closely matched resources and cannot override semantic similarity + keyword boosts (`+0.08` to `+0.25`).

### RLHF: What Works Today vs. What Is Planned

| Capability | Works Today | Planned / Not Yet Built |
| :--- | :--- | :--- |
| **UI Voting & Counter Updates** | `👍 Helpful (N)` / `👎` buttons on Top Match cards update live in `data/mock_graph_nodes.json`. | Vote buttons on secondary match cards; voting support for **Libguides** (`/api/feedback` only checks `datasets` and returns `404` for Libguide IDs!). |
| **Score Adjustment** | Global per-dataset bounded boost (`±0.04` cap, `0.003` per net vote) active in `POST /api/search`. | **Query-contextual feedback** (storing `(query_embedding, item_id, vote)` pairs instead of a single global vote count per dataset) and **actual preference/cross-encoder fine-tuning**. |
| **CLI Agents** | Not wired in. `src/library_agent.py` and `src/graph_rag_agent.py` still use raw cosine similarity only. | Share `compute_hybrid_score()` between CLI agents and `app.py`. |
| **Persistence & Abuse Prevention** | Stored in local JSON file `data/mock_graph_nodes.json`. | **Database persistence** (DynamoDB/Postgres/Neptune) — JSON votes are wiped on container redeploys or re-ingestion; **Columbia UNI auth / per-session rate limits** so one user cannot click upvote 14× to max out `+0.04`. |

---

## 4. KG Update Runbook (Sources, Script Order, Adding Datasets, Validation)

Follow this workflow whenever updating the catalog, schema, or embeddings.

### Data Sources & Outputs
* **Primary source definition:** `src/ingest_metadata.py` (contains `mock_ingest_clio()`, `mock_ingest_redivis()`, `mock_ingest_libguides()`).
* **Redivis live-sync template:** `src/redivis_connector.py` (used when clicking **"Trigger Live API Ingestion"** or calling `POST /api/admin/ingest`).
* **Compiled runtime store:** `data/mock_graph_nodes.json` (JSON containing all datasets, Libguides, and 384-d vectors read by `app.py`).
* **Graph DB exports:** `data/opencypher/` (`datasets.csv`, `libguides.csv`, `platforms.csv`, `specialists.csv`, `edges.csv`, `seed_graph.cypher`).

### Exact Script Execution Order
Run all commands from the repository root (`Columbia_Library/`):

1. **(Optional) Back up accumulated RLHF votes**  
   *Warning:* Step 2 overwrites `data/mock_graph_nodes.json` and resets `upvotes`/`downvotes` back to `0`! Save existing vote counts from `data/mock_graph_nodes.json` first if you need to preserve them.
2. **Build Graph JSON & Recompute BGE Embeddings:**
   ```bash
   python src/ingest_metadata.py
   ```
   Generates `data/mock_graph_nodes.json` (14 datasets, 8 Libguides, BGE embeddings).
3. **Export AWS Neptune / Neo4j OpenCypher Files:**
   ```bash
   python src/export_opencypher.py
   ```
   Writes CSV bulk-loader files and `seed_graph.cypher` into `data/opencypher/`.
4. **(Optional if deploying to AWS Neptune) Upload & Bulk Load to Neptune:**
   ```bash
   aws s3 cp data/opencypher/ s3://columbia-library-graph-data/opencypher/ --recursive
   # Then POST to https://<neptune-endpoint>:8182/loader (see docs/aws_deployment_guide.md)
   ```
5. **Run Validation Suite (see below):**
   ```bash
   python -m unittest tests/test_graph_rag.py
   ```
6. **Start / Restart Web App:**
   ```bash
   python app.py
   ```

*(This exact order matches `.github/workflows/ci.yml` and `Dockerfile`.)*

---

### How to Add a Dataset and Its Access Routes

There are two paths depending on whether the change should be permanent in git or quick for a live demo.

#### Path A: Permanent Code-Backed Update (Recommended)
1. Open `src/ingest_metadata.py` and add a dictionary inside `mock_ingest_clio()` (for CLIO / Open Access / AI CoP) or `mock_ingest_redivis()` (for Redivis CDP). Keep `src/redivis_connector.py` in sync if the item belongs to Redivis so `POST /api/admin/ingest` won't overwrite it with older fields.
2. Include all required routing fields:
   ```python
   {
       "id": "cdp_example_ds",
       "title": "Human-Readable Dataset Title",
       "description": "Rich description with keywords, dates, campus names, and subjects (this text is what gets embedded by BGE!).",
       "platform": "Redivis (Columbia Data Platform)",  # or "CLIO Catalog", "Open Source Repository", "CLIO AI Enhanced Repository"
       "access_level": "Restricted",                   # MUST be one of: "Restricted", "Columbia-Licensed", "Open Access"
       "manager": "Jeremiah & Ashley (CPRC / CUIT)",   # Custodian shown in alert & MANAGED_BY graph edge
       "language": "English",
       "url": "https://columbia.redivis.com/...",      # Destination for "Open Resource" / "Request Access on Redivis" button
       # Optional routing fields:
       "index_key": "965DataGate",                     # Displayed in CLIO navigation instructions if present
       "project_permissions": ["CPRC Approval Required", "Restricted Microdata DUA"],
       "upvotes": 0,
       "downvotes": 0
   }
   ```
3. **How `access_level` controls routing automatically (`static/app.js` lines 195–238):**
   * `"Restricted"` -> Renders warning banner *"AGENT ALERT: RESTRICTED ACCESS DATASET (Excluded from default CLIO search)"*, step-by-step Redivis + DUA instructions naming `manager`, and orange **"Request Access on Redivis ↗"** button linking to `url`.
   * `"Columbia-Licensed"` -> Renders *"COLUMBIA-LICENSED ACCESS"* banner (UNI login instructions, plus `index_key` hint if provided) and **"Open Resource ↗"** button.
   * `"Open Access"` -> Renders *"OPEN ACCESS DATASET"* banner and direct external **"Open Resource ↗"** button.
4. Re-run `python src/ingest_metadata.py` and `python src/export_opencypher.py`.

#### Path B: Quick Admin UI / API Addition (Temporary Demo Only)
* In the web UI, toggle **Admin Portal** (top-right) -> **+ Add New Dataset** (or `POST /api/admin/datasets`).
* `app.py` immediately computes the BGE embedding for `description` and appends to `data/mock_graph_nodes.json`.
* **Caveat:** The Admin modal currently does **not** capture `url`, `index_key`, `language`, or `project_permissions`, does not update `data/opencypher/*.csv`, and any subsequent run of `src/ingest_metadata.py` will wipe it.

---

### How to Validate After an Update

1. **Automated Unit Tests (`4 tests`):**
   ```bash
   python -m unittest tests/test_graph_rag.py
   ```
   Verifies:
   * `GET /api/stats` is online with non-zero dataset/Libguide counts.
   * `POST /api/search` for `"Where can I find IPUMS census microdata for 1790 to 1950?"` returns IPUMS as top match with `access_level == "Restricted"`.
   * `GET /api/graph` returns non-empty `nodes` and `edges`.
   * `POST /api/feedback` returns `200 success`.

2. **CLI GraphRAG Sanity Check:**
   ```bash
   python src/graph_rag_agent.py
   ```
   Confirm step-by-step vector match, Cypher query generation, and Redivis/CLIO routing print cleanly with UTF-8 output.

3. **Live API & UI Routing Checks (while `python app.py` is running):**
   * **Verify stats & graph counts:** Visit `http://localhost:5000/api/stats` and check `total_datasets`, `total_libguides`, `restricted_datasets`, and `"embedding_model": "BAAI/bge-small-en-v1.5"`.
   * **Verify your new dataset ranks #1 and routes properly:** Test a natural-language query in the UI or via PowerShell/curl:
     ```powershell
     $body = @{ query = "your new dataset topic keywords" } | ConvertTo-Json
     (Invoke-RestMethod -Uri http://localhost:5000/api/search -Method Post -Body $body -ContentType "application/json").top_match
     ```
     Confirm `title`, `access_level`, `manager`, `url`, and `score` are right, and click the action button in the browser UI to confirm the URL opens cleanly.
   * **Verify RLHF Safety Cap Check:** Ensure unrelated queries (e.g., `"India voter data 2024 Lok Sabha"`) still return the India ECI dataset rather than any heavily upvoted climate dataset.
   * **Verify OpenCypher CSV Integrity:** Check `data/opencypher/datasets.csv` and `edges.csv` row counts match `mock_graph_nodes.json`, and check `data/opencypher/seed_graph.cypher` for unescaped single quotes if your new title contained apostrophes.

---

## 5. Component Status Table

| Component | Status | What Actually Happens Today |
| :--- | :--- | :--- |
| **Hybrid Search Engine (`app.py`)** | **Done** | Real `BAAI/bge-small-en-v1.5` cosine similarity + keyword boosts + `FallbackEmbeddingModel` resilience. |
| **Restricted Access Policy & UI Routing** | **Done** | Correctly flags Restricted datasets (`HCUP`, `L2`, `IPUMS`), names custodians, shows DUA steps and Redivis links. |
| **Web UI & D3 Graph Visualizer (`static/`)** | **Done** | Responsive dark UI, Student/Admin view, D3 force graph of datasets/platforms/specialists/Libguides, unit tests passing. |
| **RLHF Ranking & Feedback API (`/api/feedback`)** | **Partial / Demo Only** | Real bounded `±0.04` tie-breaker in live search; **however** votes live in local JSON, Libguides 404 on feedback, no per-query learning, and no auth/rate-limiting. |
| **Redivis Connector (`src/redivis_connector.py`)** | **Demo Only** | Checks `redivis.current_user()` if token exists, then returns `_mock_redivis_api_payload()`. Real HTTP fetcher `_fetch_live_redivis_api()` is written but unused. |
| **CLIO / MARC & Springshare Libguides Ingestion** | **Demo Only** | Hardcoded curated dictionaries in `src/ingest_metadata.py`; no live CLIO or Springshare API calls exist. `POST /api/admin/ingest` only runs the Redivis mock payload. |
| **AWS Neptune / OpenCypher Graph DB (`src/neptune_client.py`)** | **Demo Only** | Offline Cypher query string builder + local JSON simulation. `/api/admin/cypher` ignores input text and returns 2 hardcoded dummy nodes. |
| **LLM AI Synthesis Modal (`/api/summarize`)** | **Demo Only** | Compute Engine selector updates a string flag (`GPT-4/Bedrock` vs `Ollama/Llama 3`), but endpoint returns a canned template string without calling any LLM. |
| **Multilingual Translation Search** | **Demo Only** | Language dropdown is passed to `/api/search` and echoed back, with zero server-side translation. Relies solely on monolingual English BGE token overlap. |
| **Admin Portal Auth & CRUD Persistence** | **Demo Only** | Client-side role toggle with no login; Add Dataset modal lacks `url`/`index_key`/`project_permissions` fields; state resets when ingestion runs. |
| **Production Auth (Columbia UNI / CAS) & DB Storage** | **Not Started** | No UNI SSO/CAS authentication, no DynamoDB/Postgres vote/metadata persistence. |

---

## 6. Known Issues & Half-Finished Work (Read Before Deploying!)

1. **Credentials & Token Hygiene (`src/redivis_connector.py`):**  
   `REDIVIS_API_TOKEN` must be supplied strictly via environment variables / `.env` (never hardcode tokens or personal `@columbia.edu` fallback emails in source). Each incoming student should generate their own scoped token in Redivis and keep `.env` out of git.
2. **Broken Dependency List (`requirements.txt`):**  
   `requirements.txt` only lists `flask`, `flask-cors`, `gunicorn`, `numpy` (stripped down earlier to speed up App Runner startup). However, `app.py` line 8 imports `from sentence_transformers import SentenceTransformer` unconditionally, and `Dockerfile` runs `pip install -r requirements.txt` followed immediately by `python src/ingest_metadata.py`. A clean `Dockerfile` or CI run will fail with `ModuleNotFoundError: No module named 'sentence_transformers'` unless either `sentence-transformers` is added back to `requirements.txt` or `app.py` moves the import inside `get_embedding_model()`'s `try/except`.
3. **RLHF Bug on Libguides (`/api/feedback`):**  
   In `static/app.js`, every Top Match card renders `👍 Helpful` / `👎` buttons. If the top match is a `Libguide` (e.g., querying `"medical bio-stats"` -> `lg_datatools_med`), clicking thumbs-up silently fails with HTTP `404` because `app.py:222` only searches `graph_data["datasets"]` and ignores `graph_data["libguides"]`.
4. **Partial OpenCypher Edge Export (`src/export_opencypher.py`):**  
   `docs/ontology.md` specifies `MENTIONS`, `CREATED_BY`, `TARGETS_PROGRAM`, and `RELEVANT_TO` relationships, but `export_opencypher.py` and `/api/graph` only generate `HOSTED_ON` and `MANAGED_BY`. As a result, all 8 Libguides float disconnected in the D3 Knowledge Graph visualizer and in `data/opencypher/edges.csv`.
5. **Unescaped Apostrophes in `seed_graph.cypher` (`src/export_opencypher.py` lines 94–113):**  
   Titles/programs are interpolated raw inside single quotes (`'{ds['title']}'`). Any title containing an apostrophe will break Cypher syntax when executing `seed_graph.cypher`.
6. **Embeddings Only Encode `description`:**  
   Both `src/ingest_metadata.py` and `app.py` pass only `ds["description"]` to `BGE`, leaving out `title`, `platform`, and `program`. (Keyword boosting hides most of this gap, but embedding `f"{title}. {description}"` would improve zero-keyword semantic matches.)
7. **Live Ingestion Endpoint (`/api/admin/ingest`) Mismatch:**  
   `app.py:409` encodes `r_item["description"]` without initializing `upvotes`/`downvotes` (safe via `.get`, though inconsistent), and overwrites existing Redivis entries in `data/mock_graph_nodes.json` (dropping `language` and any votes). Meanwhile `sources_synced` claims CLIO and Springshare were synced even though only Redivis mock payload ran.
8. **Repository Housekeeping (`scratch/`, `.pptx`):**  
   Several presentation decks (`*.pptx`), temporary outputs (`test_out.pptx`, `test_clean.pptx`), and one-off deck/query scripts under `scratch/` remain in the repo root. They are safe to archive or clean up if moving to a production repo.

---

## 7. Recommended Roadmap for the Next Student

1. **Immediate Cleanup & Dependencies (Week 1):** Configure a new `REDIVIS_API_TOKEN` in local `.env` and fix the `sentence-transformers` import guard in `app.py` + `requirements.txt` so CI and Docker pass cleanly.
2. **Switch Redivis & Springshare from Mock to Live:** Wire `_fetch_live_redivis_api()` into `RedivisAPIConnector` (using a new scoped CUIT/RDS token via env var) and implement a real Springshare LibGuides API v1.2 fetcher + CLIO MARC/Blacklight JSON fetcher.
3. **Fix Libguide Edges & Feedback:** Add `MENTIONS` and `TARGETS_PROGRAM` edges in `src/ingest_metadata.py` and `src/export_opencypher.py`; allow `/api/feedback` to vote on Libguides and migrate vote storage out of `mock_graph_nodes.json` into a persistent database.
4. **Upgrade RLHF & LLM Endpoints:** Log `(query_text, chosen_id, vote, timestamp)` events to evaluate ranking quality over time, and wire `/api/summarize` to actual Columbia-approved OpenAI/Bedrock or local Ollama endpoints instead of the placeholder string.
5. **Connect Real AWS Neptune:** Replace `simulate_neptune_response()` and `/api/admin/cypher` mocks with `boto3` / `requests` SigV4 calls to `NEPTUNE_ENDPOINT`.
