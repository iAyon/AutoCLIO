# AutoClioDS (CLIO Data) — Handoff Runbook

**Platform Name:** `AutoClioDS` — Label: `CLIO Data` *(formerly `AutoCLIO` / `ColumbiaLibraryDataGraph`)*  
**Repository:** `https://github.com/iAyon/AutoCLIO`  
**Author:** Ayon Roy  
**Current Tester (Dec 2026):** Ray *(internal evaluation prior to post-Dec 28 onboarding)*  
**Date:** December 2026  
**Purpose:** Operational, architectural, and troubleshooting handoff so an incoming student or tester can run, update, validate, and continue building **AutoClioDS** (`CLIO Data`) without prior context.

This project adapts the agentic Knowledge Graph (KG) patterns from **AutoClimDS** to solve data fragmentation across Columbia University Libraries (**CLIO**, **Redivis / Columbia Data Platform**, **Springshare Libguides**, and **open-source datasets**).

---

## 1. Quick Start & Repository Architecture

### Prerequisites
* **Clone repo:** `git clone https://github.com/iAyon/AutoCLIO.git && cd AutoCLIO`
* **Python 3.11** (tested locally on Python 3.11.9 and `python:3.11-slim` in Docker/CI)
* **Install dependencies:**
  * `requirements.txt` contains lightweight runtime packages (`flask`, `flask-cors`, `gunicorn`, `numpy`) so AWS App Runner boots quickly using precomputed embeddings and `FallbackEmbeddingModel`.
  * `requirements-ml.txt` includes `-r requirements.txt` plus `sentence-transformers` and `redivis` for full local development, BGE embedding ingestion (`ingest_metadata.py`), Docker builds, and GitHub Actions CI:
  ```bash
  pip install -r requirements-ml.txt
  ```
* **Environment config (optional):** copy `.env.example` to `.env` and populate secrets/endpoints (`.env` is gitignored). Never commit `.env` or API tokens.

### Start the App & Run Tests
```bash
# 1. Start the Flask web server + REST API + D3 UI (port 5000)
python app.py

# 2. Run the automated verification suite (12 non-destructive tests)
python -m unittest -v tests/test_graph_rag.py
```
Open **[http://localhost:5000](http://localhost:5000)** (or `http://127.0.0.1:5000`).  
* First query/startup loads `BAAI/bge-small-en-v1.5` from Hugging Face (cached locally afterwards). If `sentence-transformers` is unavailable, `app.py` falls back cleanly to `FallbackEmbeddingModel` (384-d hashed word vector).
* Live AWS App Runner mock-up/sandbox URL (for internal feedback from Ray & the Columbia Library research team): **[https://hrpjjwa3wf.us-east-1.awsapprunner.com](https://hrpjjwa3wf.us-east-1.awsapprunner.com)** (built from `Dockerfile` via CodeBuild `autoclio-docker-build` $\rightarrow$ ECR `autoclio:latest`, with `ADMIN_API_KEY` protecting `/api/admin/*` mutations; see `docs/aws_deployment_guide.md` and `docs/TESTING_GUIDE.md`).

### Repository File Map

| Path | Purpose |
| :--- | :--- |
| `app.py` | Flask backend: hybrid vector+keyword+RLHF search (`/api/search`), RLHF voting (`/api/feedback`), graph API (`/api/graph`), CRUD admin endpoints, lazy BGE loader + `FallbackEmbeddingModel`. |
| `static/index.html`, `static/app.js`, `static/styles.css` | Single-page web UI: Student Discovery view, D3.js force-directed Knowledge Graph visualizer, RLHF thumbs-up/down buttons, Restricted access step-by-step routing banners, and Admin Portal. |
| `src/ingest_metadata.py` | Builds curated CLIO/Open-Source/AI-CoP/Redivis/Libguide catalog entries, generates 384-d `BAAI/bge-small-en-v1.5` embeddings, and writes `data/mock_graph_nodes.json`. |
| `src/export_opencypher.py` | Reads `data/mock_graph_nodes.json` and writes AWS Neptune / Neo4j CSV bulk-load files + `seed_graph.cypher` into `data/opencypher/`. |
| `src/redivis_connector.py` | Connector for `columbia.redivis.com`: validates Redivis SDK auth when `REDIVIS_API_TOKEN` is set; currently returns curated `_mock_redivis_api_payload()` (live HTTP helper `_fetch_live_redivis_api()` is defined but unused). |
| `src/neptune_client.py` | OpenCypher traversal query builder (`Dataset` and `Libguide` 1–2 hop queries) and offline local simulation against `mock_graph_nodes.json`. |
| `src/library_agent.py` | Minimal CLI semantic-search prototype + restricted access alert printer (cosine similarity only). |
| `src/graph_rag_agent.py` | CLI 4-step GraphRAG prototype (BGE cosine search $\rightarrow$ simulated Neptune Cypher traversal $\rightarrow$ LLM JSON context payload $\rightarrow$ policy routing). |
| `data/mock_graph_nodes.json` | Compiled runtime store (14 datasets + 8 Libguides + 384-d embeddings + runtime RLHF vote counts). |
| `data/opencypher/` | Bulk-loader CSVs (`datasets.csv`, `libguides.csv`, `platforms.csv`, `specialists.csv`, `programs.csv`, `edges.csv`) and `seed_graph.cypher`. |
| `docs/ontology.md` | Target property-graph ontology (5 node labels, 6 edge types). |
| `docs/aws_deployment_guide.md` | Architecture diagram & AWS App Runner / Neptune / ECR / ECS deployment walkthrough. |
| `tests/test_graph_rag.py` | Non-destructive `unittest` suite (12 tests covering UI assets, stats, search routing, RLHF bounded cap & Libguide voting, CRUD + routing fields, vote-preserving ingest, OpenCypher exports, fallback embedder). |
| `Dockerfile`, `docker-compose.yml`, `requirements-ml.txt`, `scripts/deploy_aws.ps1`, `.github/workflows/ci.yml` | Containerization, ML ingestion dependencies, AWS ECR push automation, and GitHub Actions CI pipeline. |
| `AutoClimDS_Columbia_Library.pptx`, `Columbia_Knowledge_Graph_and_RLHF.pptx` | Briefing slide decks comparing AutoClimDS's original KG to Columbia's BGE + hybrid + bounded-RLHF architecture. |

### Environment Variables Reference (`.env.example` / `docker-compose.yml`)

| Variable | Actively Read By Code? | Default / Notes |
| :--- | :--- | :--- |
| `PORT` | **Yes** (`app.py`) | Defaults to `5000`. |
| `NEPTUNE_ENDPOINT` | **Yes** (`src/neptune_client.py`) | Used in `/api/admin/cypher` response metadata & query framing; defaults to placeholder URL unless set. |
| `REDIVIS_API_TOKEN` | **Yes** (`src/redivis_connector.py`) | Triggers `redivis.current_user()` SDK check if set; unset runs in offline schema mode. |
| `HF_TOKEN` | Hugging Face libs (optional) | Silences unauthenticated HF Hub rate-limit warnings when loading `BAAI/bge-small-en-v1.5`. |
| `COMPUTE_MODE`, `OPENAI_API_KEY` | **No** (placeholder in `.env.example`) | `app.py` manages compute mode in memory (`Cloud LLM` vs `Local Compute LLM`) and does not yet call OpenAI/Bedrock/Ollama. |
| `ADMIN_API_KEY` | **Yes** (`app.py`) | When set (as on AWS App Runner), requires matching `X-Admin-Key` header on mutating `/api/admin/*` routes (`POST`/`DELETE`). Unset locally allows zero-auth local dev. |

---

## 2. Columbia Libraries Knowledge Graph

### Design Shift from AutoClimDS
In the original AutoClimDS concept, discovery relied heavily on rigid graph/keyword lookups that failed whenever a researcher phrased concepts differently from catalog metadata. For Columbia Libraries, we replaced strict graph-only lookup with **Hybrid GraphRAG**:
1. **Dense Semantic Vectors (`BAAI/bge-small-en-v1.5`):** Encodes dataset and Libguide descriptions into 384-dimensional vectors and prefixes queries with `"Represent this sentence for searching relevant passages: "`. For example, searching *"medical bio-stats"* surfaces Rafael A. Irizarry's R textbooks inside the Medical Campus Data Analysis Tools Libguide.
2. **Lexical Keyword Boost & Confidence Floor:** Combines semantic similarity with word-boundary lexical overlap (`+0.08` title, `+0.04` description, length-damped on verbose queries `>8` tokens and capped at `+0.22`) so specific acronyms/years (`"965DataGate"`, `"India voter data 2024"`, `"IPUMS 1850"`) stay anchored at #1 while generic words (`data`, `research`, `historical`, `datasets`) don't inflate unrelated long emails. Queries scoring below `DIRECT_MATCH_MIN_SCORE` (`0.725`) return `confidence_status: "low_confidence"` with a Research Data Services (RDS) referral card.
3. **Graph Relationship Schema (`docs/ontology.md`):** Links `Dataset`, `Libguide`, `Platform`, `SubjectSpecialist`, and `AcademicProgram` nodes for D3 visualization and OpenCypher traversal.

### Data Sources Currently Included (`data/mock_graph_nodes.json`)
The catalog currently indexes **14 datasets** and **8 Libguides** across four platforms. *(Note: All catalog entries today are curated metadata defined in `src/ingest_metadata.py` and `src/redivis_connector.py` rather than live API scrapes—see Sections 5 & 6.)*

| Source / Platform | Items | Examples | Live API vs. Curated Mock |
| :--- | :--- | :--- | :--- |
| **CLIO Catalog (`965DataGate`)** | 3 datasets | Numeric Data Collection, Public Opinion Poll Data Collection, Licensed Election Data Collection | **Curated mock** reflecting real CLIO `965DataGate` holdings (migrating to Redivis). |
| **Redivis (Columbia Data Platform)** | 6 datasets | **Restricted:** HCUP, L2 Voter Data, IPUMS Full Count Census (1790–1950). **Licensed:** CIESIN Data of the Earth, Geospatial (Eric), Textual/Linguistics (Moacir). | **SDK auth check + curated payload** (`redivis.current_user()` runs if `REDIVIS_API_TOKEN` is set, then returns `_mock_redivis_api_payload()`). |
| **Open Source Repositories** | 2 datasets | Election Commission of India (ECI) & Lok Sabha 2024, NASA Earth Science & Climate | **Curated mock** representing open datasets absent from CLIO. |
| **CLIO AI Enhanced Repository** | 3 datasets | Amazon Rainforest Biodiversity, Great Barrier Reef Chemistry, Multilingual Global Academic Literature | **Demo / AI CoP mock** datasets for cross-lingual and RLHF testing. |
| **Springshare Libguides / Subject Guides** | 8 Libguides | International Data Guide (SIPA MPA-ESP), Data Analysis Tools Guide (Medical Campus R), Numeric Data, Public Opinion Poll, Election Data, Data for Research, Business Data, Math & Statistics | **Curated mock** summaries + real Columbia Libguide URLs. |

### How Restricted Datasets Are Represented & Routed
Standard CLIO searches exclude restricted faculty-funded datasets hosted on Redivis (`HCUP`, `L2 Voter Data`, `IPUMS 1790-1950`). In `data/mock_graph_nodes.json` and `docs/ontology.md`, restricted datasets carry:
* `"access_level": "Restricted"` *(distinct from `"Columbia-Licensed"` and `"Open Access"`)*
* `"platform": "Redivis (Columbia Data Platform)"`
* `"manager"`: Named data custodian(s) responsible for access approvals
* `"url"`: Direct portal/workspace link on `columbia.redivis.com` or provider
* `"project_permissions"`: Array of DUA / approval prerequisites (e.g., `["Restricted Access", "DUA Required", "Jeremiah Custodian Approval"]`, `["CPRC Approval Required", "Restricted Microdata DUA"]`, `["IPUMS Authorization Required", "CPRC Data Engineer Review"]`)
* Graph edges exported to OpenCypher: `(Dataset)-[:HOSTED_ON]->(Platform)` and `(Dataset)-[:MANAGED_BY]->(SubjectSpecialist)`.

When a query matches a `"Restricted"` dataset, the web UI (`static/app.js`) and CLI agents (`src/library_agent.py`, `src/graph_rag_agent.py`) display a **Restricted Access Alert** explaining that the dataset is excluded from default CLIO search, listing step-by-step access instructions (open Redivis, authenticate with Columbia UNI, submit DUA to `manager`), and rendering the **"Request Access on Redivis ↗"** action button.

### Contacts at Columbia Libraries & Campus Custodians
Named contacts currently recorded in graph metadata (`src/ingest_metadata.py` & `src/redivis_connector.py`):

| Contact / Unit | Role / Datasets Covered | Notes for Incoming Student |
| :--- | :--- | :--- |
| **Jeremiah** | **HCUP** (`cdp_hcup`), co-custodian for **L2 Voter Data** (`cdp_l2_voter`) & **IPUMS Census** (`cdp_ipums_census`) | Primary Redivis / RDS custodian for restricted Morningside & Medical campus microdata. |
| **Ashley (CPRC / CUIT)** | Co-custodian for **L2 Micro-Level Election Voter Data** (`cdp_l2_voter`) & **IPUMS Restricted US Census** (`cdp_ipums_census`) | Columbia Population Research Center (CPRC) / CUIT data engineer review. |
| **Eric** | **Licensed Geospatial & Spatial Analytics Datasets** (`cdp_geospatial_eric`) | Spatial layers & GIS boundaries migrated to Redivis CDP. |
| **Moacir** | **Textual & Computational Linguistics Corpus** (`cdp_text_moacir`) | Digital humanities & text mining corpora migrated to Redivis CDP. |
| **RDS Librarian & CIESIN** | `965DataGate` numeric/poll/election collections & **Columbia CIESIN Data Catalog** (`dataset_ciesin_earth`) | General Research Data Services queue + SIPA MPA-ESP Earth data. |
| **Subject Libraries (Unit-level)** | South Asian Studies & Political Science RDS (`open_india_election`), Environmental Science (`open_amazon_biodiversity`), Chemistry & Earth Sciences (`open_barrier_reef`), Global Studies & CUIT AI (`clio_multilingual_global`) | Currently stored as unit names only. |

> **Action item:** `docs/ontology.md` includes `email` and `role` on `SubjectSpecialist` nodes, but email addresses are not yet stored in `mock_graph_nodes.json`. Confirm current `@columbia.edu` emails with the PI / RDS before enabling automated mailto links or production launch.

---

## 3. RLHF Re-Ranking (Feedback Loop)

### How Feedback Is Collected Today
Every **Top Match** card in the UI (`static/app.js`) renders `👍 Helpful (N)` and `👎` buttons. Clicking either triggers `POST /api/feedback`:
```json
{ "id": "cdp_l2_voter", "vote": "upvote" }
```
`app.py` (lines 214–233) looks up `id` in `graph_data["datasets"]`, increments `upvotes` or `downvotes`, and writes `data/mock_graph_nodes.json` back to disk immediately ("1-second feedback loop").

### How Feedback Affects Ranking Today
Inside `compute_hybrid_score()` (`app.py`, lines 125–140):
```python
kw_boost = min((title_matches * 0.08) + (desc_matches * 0.04), 0.25)
fb_boost = min(0.04, max(-0.04, (upvotes - downvotes) * 0.003))
adjusted_score = min(0.999, round(sem_score + kw_boost + fb_boost, 4))
```
**Why the `±0.04` Safety Cap exists:** Earlier AutoClimDS-style iterations allowed unconstrained upvote accumulation, letting a popular climate dataset (*Amazon Rainforest*) win unrelated queries like *"India voter data 2024"*. Clamping `fb_boost` to `[-0.04, +0.04]` caps human feedback at $\pm 4\%$, turning votes into a controlled **tie-breaker** that cannot override title/description relevance (`+0.08` to `+0.25`).

### RLHF: What Works Today vs. What Is Planned

| Capability | Works Today | Planned / Not Yet Built |
| :--- | :--- | :--- |
| **UI Voting & Persistence** | `👍 Helpful (N)` / `👎` buttons on Top Match cards persist `upvotes`/`downvotes` for **both Datasets and Libguides** in `mock_graph_nodes.json`, and `/api/admin/ingest` preserves existing votes. | Voting on secondary match cards. |
| **Scoring Formula** | Bounded global per-dataset adjustment (`±0.04` cap, `0.003` per net vote) active live in `POST /api/search`. | **Query-contextual feedback** (`(query_embedding, item_id, vote)` logging) and **offline reranker/cross-encoder training**. |
| **CLI Agents** | Not integrated (`library_agent.py` & `graph_rag_agent.py` use raw cosine score only). | Share `compute_hybrid_score()` across web app and CLI agents. |
| **Storage & Auth** | Saved to local JSON (`data/mock_graph_nodes.json`), wiped on container redeploy or re-ingestion. | Persistent database storage (Postgres/DynamoDB/Neptune) + Columbia UNI auth / rate-limiting to prevent repeated-click vote stuffing. |

---

## 4. KG Update Runbook (Sources, Script Order, Adding Datasets, Validation)

### Exact Script Execution Order
Run from the repository root (`AutoCLIO/`):

1. **(Optional) Back up accumulated RLHF votes**  
   *Warning:* Step 2 overwrites `data/mock_graph_nodes.json` and resets `upvotes`/`downvotes` back to `0`! Record or back up vote counts from `data/mock_graph_nodes.json` first if needed.
2. **Build Graph JSON & Recompute BGE Embeddings:**
   ```bash
   python src/ingest_metadata.py
   ```
   Generates `data/mock_graph_nodes.json` (14 datasets, 8 Libguides, 384-d BGE embeddings).
3. **Export OpenCypher CSVs & Cypher Seed File:**
   ```bash
   python src/export_opencypher.py
   ```
   Writes `datasets.csv`, `libguides.csv`, `platforms.csv`, `specialists.csv`, `edges.csv`, and `seed_graph.cypher` in `data/opencypher/`.
4. **(Optional for AWS Neptune) Upload & Bulk Load to S3/Neptune:**
   ```bash
   aws s3 cp data/opencypher/ s3://columbia-library-graph-data/opencypher/ --recursive
   # POST s3 path to https://<neptune-endpoint>:8182/loader (see docs/aws_deployment_guide.md)
   ```
5. **Run Full Verification Suite:**
   ```bash
   python -m unittest -v tests/test_graph_rag.py
   python src/graph_rag_agent.py
   python src/library_agent.py
   ```
6. **Start / Restart Web Server:**
   ```bash
   python app.py
   ```

---

### How to Add a Dataset and Its Access Routes

#### Path A: Permanent Code-Backed Update (Recommended)
1. Open `src/ingest_metadata.py` and add an entry inside `mock_ingest_clio()` (CLIO / Open Access / AI CoP) or `mock_ingest_redivis()` (Redivis CDP). Mirror Redivis entries inside `_mock_redivis_api_payload()` in `src/redivis_connector.py` so clicking **"Trigger Live API Ingestion"** (`POST /api/admin/ingest`) stays consistent.
2. Populate the required schema & access routing fields:
   ```python
   {
       "id": "cdp_example_ds",
       "title": "Human-Readable Dataset Title",
       "description": "Rich description with keywords, dates, campus names, and subjects (embedded by BGE).",
       "platform": "Redivis (Columbia Data Platform)",  # or "CLIO Catalog", "Open Source Repository", "CLIO AI Enhanced Repository"
       "access_level": "Restricted",                   # MUST be: "Restricted", "Columbia-Licensed", or "Open Access"
       "manager": "Jeremiah & Ashley (CPRC / CUIT)",   # Displayed in UI alert & MANAGED_BY graph edge
       "language": "English",
       "url": "https://columbia.redivis.com/...",      # Target of "Open Resource" / "Request Access on Redivis" button
       "index_key": "965DataGate",                     # Optional: shown in CLIO catalog instructions
       "project_permissions": ["CPRC Approval Required", "Restricted Microdata DUA"],
       "upvotes": 0,
       "downvotes": 0
   }
   ```
3. **Access Route Behavior (`static/app.js` lines 195–238):**
   * `"Restricted"` $\rightarrow$ Red/amber **AGENT ALERT** ("Excluded from default CLIO catalog search"), 3-step DUA instructions naming `manager`, and orange **"Request Access on Redivis ↗"** button to `url`.
   * `"Columbia-Licensed"` $\rightarrow$ **COLUMBIA-LICENSED ACCESS** banner (UNI login instructions + `index_key` hint if present) and **"Open Resource ↗"** button.
   * `"Open Access"` $\rightarrow$ **OPEN ACCESS DATASET** banner and direct **"Open Resource ↗"** link.
4. Re-run `python src/ingest_metadata.py` and `python src/export_opencypher.py`.

#### Path B: Quick Admin UI / API Addition (Temporary Demo Only)
* Toggle **Admin Portal** $\rightarrow$ **+ Add New Dataset** (`POST /api/admin/datasets`). Supports `url`, `index_key`, and comma-separated `project_permissions`, immediately computes a BGE embedding on `description`, and saves to `mock_graph_nodes.json`.
* **Caveat:** Adding via UI does not automatically regenerate `data/opencypher/*.csv`, and will be wiped on a full `python src/ingest_metadata.py` run.

---

### How to Validate After an Update

1. **Automated Suite (12 tests, non-destructive):**
   ```bash
   python -m unittest -v tests/test_graph_rag.py
   ```
   Verifies static frontend routes, `/api/stats`, `/api/compute`, restricted dataset search (`IPUMS`, `L2`, `HCUP`), open & Libguide search + `400` empty validation, RLHF $\pm 0.04$ bounded clamping math, `/api/feedback` (Datasets, Libguides, and unknown 404), `/api/graph` (Datasets, Libguides, Platforms, Specialists, AcademicPrograms + `MENTIONS`/`TARGETS_PROGRAM` edges), `/api/summarize`, `/api/admin/cypher`, full Dataset/Libguide Admin CRUD with routing fields, vote-preserving `/api/admin/ingest`, OpenCypher CSV row counts, and `FallbackEmbeddingModel`.
2. **CLI Agents & Connector Verification:**
   ```bash
   python src/library_agent.py
   python src/graph_rag_agent.py
   python src/redivis_connector.py
   ```
3. **Live Browser / API Verification (while `python app.py` runs):**
   * Open `http://localhost:5000` (check D3 Knowledge Graph renders, badges populate from `/api/stats`).
   * Query your new dataset and confirm `top_match.title`, `access_level`, `manager`, and `url` render the right banner and working link.
   * Test empty query handling (`POST /api/search` with whitespace returns `400`) and verify `"India voter data 2024 Lok Sabha"` still returns `open_india_election` even after upvotes on unrelated items.
   * Inspect `data/opencypher/datasets.csv`, `edges.csv`, and `seed_graph.cypher` for expected counts and check for unescaped apostrophes in titles.

---

## 5. REST API Reference (`app.py`)

| Method & Route | Description | Key Payload / Response Behavior |
| :--- | :--- | :--- |
| `GET /`, `/<path>` | Serves `static/index.html` and static JS/CSS. | Falls back to `index.html` for unknown paths. |
| `GET /api/stats` | Catalog counts, platforms, embedding model, compute mode. | Returns `total_datasets`, `total_libguides`, `restricted_datasets`, `status: "online"`. |
| `GET / POST /api/compute` | Get or switch UI LLM compute engine label. | Accepts `"Cloud LLM (OpenAI GPT-4 / AWS Bedrock)"` or `"Local Compute LLM (Ollama / Llama 3)"`. |
| `POST /api/search` | Hybrid BGE semantic + keyword + RLHF search. | Body: `{"query": "...", "language": "English"}`. Returns `top_match`, top 6 `all_results`, and `neptune_graph_context`. `400` if empty. |
| `POST /api/feedback` | Increment `upvotes` or `downvotes` on Datasets or Libguides in JSON. | Body: `{"id": "...", "vote": "upvote"\|"downvote"}`. `404` on unknown IDs. |
| `POST /api/summarize` | AI synthesis modal text. | Returns template synthesis + static Python/R recommendations *(demo placeholder)*. |
| `GET /api/graph` | Nodes & edges JSON for the D3 force graph. | Emits Dataset, Libguide, Platform, SubjectSpecialist, AcademicProgram nodes and `HOSTED_ON`, `MANAGED_BY`, `TARGETS_PROGRAM`, `MENTIONS` edges. |
| `GET / POST /api/admin/datasets` | List datasets (embeddings stripped) or add/upsert dataset. | Supports `url`, `index_key`, `language`, `project_permissions`; preserves votes on upsert and encodes `description`. |
| `DELETE /api/admin/datasets/<id>` | Delete a dataset by ID from JSON. | Returns confirmation message. |
| `GET / POST /api/admin/libguides` | List or add/upsert a Libguide node. | Supports `url` and `language`; encodes `description` and saves to JSON. |
| `DELETE /api/admin/libguides/<id>` | Delete a Libguide by ID from JSON. | Returns confirmation message. |
| `POST /api/admin/ingest` | Runs `RedivisAPIConnector().fetch_columbia_datasets()` and re-embeds. | Preserves existing RLHF `upvotes`/`downvotes` & `language`; claims CLIO/Springshare sync in status message. |
| `POST /api/admin/cypher` | Admin Cypher Workbench endpoint. | Validates non-empty `query` (`400` if empty); returns simulated hardcoded Amazon/Reef sample nodes *(demo only)*. |

---

## 6. Component Status Table

| Component | Status | What Actually Happens Today |
| :--- | :--- | :--- |
| **Hybrid Search Engine (`app.py`)** | **Done** | Real `BAAI/bge-small-en-v1.5` cosine similarity + keyword boosts + unclipped tie-breaking + lazy import + `FallbackEmbeddingModel` resilience. |
| **Restricted Access Policy & UI Routing** | **Done** | Flags Restricted datasets (`HCUP`, `L2`, `IPUMS`), names custodians, displays DUA steps and Redivis links. |
| **Web UI & D3 Graph Visualizer (`static/`)** | **Done** | Responsive UI, Student/Admin switch, connected 5-type D3 force graph (including `MENTIONS` & `TARGETS_PROGRAM`), Admin routing inputs, working links. |
| **Automated Test Suite & CI (`tests/`, `ci.yml`)** | **Done** | 12 non-destructive unit tests covering endpoints, access routing, RLHF clamping & Libguide voting, CRUD, OpenCypher exports, fallback model; CI uses `requirements-ml.txt`. |
| **RLHF Ranking & Feedback API (`/api/feedback`)** | **Partial / Demo Only** | Real bounded `±0.04` tie-breaker on Datasets & Libguides (preserved across `/api/admin/ingest`); **however** stored only in local JSON, no per-query learning, and no auth/rate-limiting. |
| **Redivis Connector (`src/redivis_connector.py`)** | **Demo Only** | Checks `redivis.current_user()` if `REDIVIS_API_TOKEN` exists, then returns `_mock_redivis_api_payload()`. Real `_fetch_live_redivis_api()` HTTP method exists but is unused. |
| **CLIO / MARC & Springshare Libguides Ingestion** | **Demo Only** | Curated Python dicts in `src/ingest_metadata.py`; no live CLIO or Springshare API calls exist. `POST /api/admin/ingest` only invokes the Redivis mock payload. |
| **AWS Neptune / OpenCypher Graph DB (`src/neptune_client.py`)** | **Demo Only** | Offline Cypher query builder + local JSON simulation. `/api/admin/cypher` returns 2 hardcoded dummy rows regardless of query text. |
| **LLM AI Synthesis Modal (`/api/summarize`)** | **Demo Only** | Compute Engine selector switches a state string, but endpoint returns a canned template string without calling GPT-4, Bedrock, or Ollama. |
| **Multilingual Translation Search** | **Demo Only** | Language selector is echoed in JSON with zero server-side translation. Cross-lingual matches rely solely on monolingual English BGE token overlap. |
| **Admin Portal Auth & Persistent DB Storage** | **Demo Only / Not Started** | Client-side role toggle with no login; `/api/admin/*` unprotected; runtime CRUD & votes live in `mock_graph_nodes.json` rather than Postgres/DynamoDB. |
| **Production Auth (Columbia UNI / CAS)** | **Not Started** | No UNI SSO/CAS authentication. |

---

## 7. Known Issues & Remaining Gaps

1. **Credentials & Token Hygiene (`src/redivis_connector.py`):**  
   `REDIVIS_API_TOKEN` is read strictly from environment variables (never hardcode tokens or personal `@columbia.edu` fallbacks in source). `.env` is ignored in `.gitignore`.
2. **Whole-File JSON Persistence & Concurrency (`app.py`):**  
   `/api/feedback`, `/api/admin/datasets`, `/api/admin/libguides`, and `/api/admin/ingest` overwrite all of `data/mock_graph_nodes.json` on each request without file locking. Under concurrent traffic this risks lost updates, and container restarts wipe runtime votes.
3. **Admin Authentication & Live vs Mock Scope:**  
   Mutating `/api/admin/*` routes (`POST`/`DELETE`) are protected via `ADMIN_API_KEY` (`X-Admin-Key` header) when set in environment variables (enabled on AWS App Runner), while Columbia UNI / CAS SSO is not yet integrated.
4. **CLI Agents vs. Web Scoring Divergence & `description`-Only Embeddings:**  
   `src/library_agent.py` and `src/graph_rag_agent.py` rank purely by raw cosine similarity (`sem_score`), ignoring keyword boosts and the RLHF `±0.04` cap used in `app.py`. Both `ingest_metadata.py` and `app.py` also embed only `description` rather than `f"{title}. {description}"`.
5. **Remaining Ontology Edges & Mocked Integrations:**  
   `HOSTED_ON`, `MANAGED_BY`, `TARGETS_PROGRAM`, and `MENTIONS` are exported in `data/opencypher/edges.csv` and resolved in `/api/graph` and `NeptuneGraphClient.simulate_neptune_response()`, while `CREATED_BY` (`Libguide -> SubjectSpecialist`) and `RELEVANT_TO` (`Dataset -> AcademicProgram`) are not yet populated. `/api/summarize`, `/api/admin/cypher`, and Redivis/CLIO/Springshare sync remain simulated/mocked.
6. **Local Workspace Clutter:**  
   Temporary slide test scripts/outputs (`scratch/build_*.py`, etc.) may exist locally in untracked paths; keep repo pushes clean by tracking only production assets.

---

## 8. Troubleshooting Quick Reference

| Symptom | Cause | Fix |
| :--- | :--- | :--- |
| `ModuleNotFoundError: No module named 'sentence_transformers'` when running `ingest_metadata.py` or `library_agent.py` | Only `requirements.txt` (lightweight web runtime) was installed. | Run `pip install -r requirements-ml.txt`. |
| `POST /api/search` takes ~2–3s per request on Windows when using `localhost` | Python `requests` / PowerShell tries IPv6 `::1` before IPv4 `127.0.0.1` against Flask's IPv4 socket. | Use `http://127.0.0.1:5000` for scripts and load tests. |
| Previously collected RLHF `upvotes`/`downvotes` vanished | `python src/ingest_metadata.py` overwrote `data/mock_graph_nodes.json` (note: `/api/admin/ingest` preserves votes). | Back up vote fields before running `ingest_metadata.py`, or migrate votes to SQLite/Postgres/DynamoDB. |
| Unauthenticated HF Hub warning on startup | `HF_TOKEN` not set in `.env`. | Safe to ignore locally once weights are cached; set `HF_TOKEN` to avoid rate limits. |

---

## 9. Recommended Roadmap for the Next Student

1. **Protect Admin Routes (Week 1):** Add `ADMIN_API_KEY` or Columbia UNI/CAS auth in front of `/api/admin/*` routes.
2. **Unify CLI & Web Scoring + Richer Embeddings:** Move `_score_components` / `extract_query_keywords` into a shared `src/` helper used by `app.py`, `library_agent.py`, and `graph_rag_agent.py`, and embed `f"{title}. {description}"`.
3. **Log Contextual RLHF & Persist Votes in a DB:** Move vote counts + `(query, item_id, vote, timestamp)` logs from `mock_graph_nodes.json` into SQLite/Postgres/DynamoDB so full re-ingestion never resets feedback and contextual reranking becomes possible.
4. **Switch Redivis, CLIO, & Springshare from Mock to Live:** Wire `_fetch_live_redivis_api()` into `RedivisAPIConnector` (using a scoped CUIT/RDS token via `.env`) and implement real Springshare LibGuides v1.2 + CLIO MARC/Blacklight API fetchers.
5. **Wire Live LLM Synthesis, Multilingual Search, & Real AWS Neptune:** Connect `/api/summarize` to Columbia-approved OpenAI/Bedrock or local Ollama inference, enable multilingual embeddings (`BAAI/bge-m3`) or query translation, add `CREATED_BY` / `RELEVANT_TO` ontology edges, and replace `simulate_neptune_response()` / `/api/admin/cypher` mocks with SigV4 `boto3`/`requests` calls to `NEPTUNE_ENDPOINT`.
