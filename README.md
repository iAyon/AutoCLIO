# AutoClioDS (CLIO Data)

This repository ([`iAyon/AutoCLIO`](https://github.com/iAyon/AutoCLIO)) contains the architecture and web platform for **AutoClioDS** (*CLIO Data* — formerly *AutoCLIO* / *Columbia Library Data Graph*), a GraphRAG discovery system designed to solve data fragmentation across Columbia University Libraries resources (**CLIO**, **Redivis / Columbia Data Platform**, **Springshare Libguides**, and **open-source datasets**).

This architecture adapts the agentic Knowledge Graph (KG) patterns established in the **AutoClimDS** project, upgrading retrieval with dense `BAAI/bge-small-en-v1.5` semantic embeddings, lexical keyword boosting, and a bounded RLHF human-feedback loop (`±0.04`).

> **New to this project?** Start with [`docs/HANDOFF.md`](docs/HANDOFF.md) for the engineering runbook or [`docs/TESTING_GUIDE.md`](docs/TESTING_GUIDE.md) for the internal sandbox testing guide.

---

## Problem Statement

Columbia Library affiliates face a fragmented data ecosystem:
1. **Libguides:** Created by subject specialists or RDS with curated guides and instructions, but scattered across separate URLs and distinct from catalog records.
2. **CLIO:** The main catalog (e.g., `965DataGate`), which indexes licensed collections but excludes external open-source datasets (NASA, Election Commission of India) and faculty-funded restricted datasets.
3. **Redivis (Columbia Data Platform):** Hosts restricted and specialized datasets (`HCUP`, `L2 Voter Data`, `IPUMS Full Count Census 1790–1950`, Geospatial, Linguistics) that are invisible to standard CLIO searches.

---

## Solution Architecture: Knowledge Graph, Hybrid Search & RLHF

1. **Ontology & OpenCypher Graph ([`docs/ontology.md`](docs/ontology.md)):** Maps relationships across `Dataset`, `Libguide`, `Platform`, `SubjectSpecialist`, and `AcademicProgram` nodes, with bulk CSV & Cypher exports in `data/opencypher/`.
2. **Hybrid Vector + Keyword Search ([`app.py`](app.py)):** Encodes catalog descriptions into 384-d vectors using `BAAI/bge-small-en-v1.5` and pairs cosine similarity with exact lexical matching (e.g., searching `"medical bio-stats"` surfaces Rafael A. Irizarry's R textbooks in the Medical Campus Libguide).
3. **Restricted Access Routing:** Detects `Restricted` datasets on Redivis and displays custodian contacts (e.g., `Jeremiah`, `Ashley (CPRC / CUIT)`), required DUA steps, and direct portal links.
4. **Bounded RLHF Re-Ranking:** Collects `👍 Helpful` / `👎` feedback on both Datasets and Libguides via `/api/feedback`, applying a `[-0.04, +0.04]` clamp so popularity votes act as a controlled tie-breaker without distorting unrelated queries.

---

## Directory Structure

* [`docs/HANDOFF.md`](docs/HANDOFF.md): Complete operational handoff runbook, status table, and known gaps.
* [`docs/TESTING_GUIDE.md`](docs/TESTING_GUIDE.md): Plain-English internal testing guide for Ray and the Columbia Library research team.
* [`docs/ontology.md`](docs/ontology.md): Knowledge Graph node/edge schema and export coverage.
* [`docs/aws_deployment_guide.md`](docs/aws_deployment_guide.md): AWS App Runner, Neptune, ECR, and ECS deployment walkthrough.
* [`app.py`](app.py): Flask backend serving search, RLHF feedback, graph JSON, and Admin CRUD APIs.
* [`static/`](static/): Single-page UI (`index.html`, `app.js`, `styles.css`) with interactive D3 Knowledge Graph visualizer.
* [`src/ingest_metadata.py`](src/ingest_metadata.py): Ingests curated metadata and computes BGE embeddings into `data/mock_graph_nodes.json`.
* [`src/export_opencypher.py`](src/export_opencypher.py): Exports deterministic OpenCypher CSVs and `seed_graph.cypher` into `data/opencypher/`.
* [`src/redivis_connector.py`](src/redivis_connector.py), [`src/neptune_client.py`](src/neptune_client.py): Redivis API & AWS Neptune OpenCypher connectors.
* [`src/library_agent.py`](src/library_agent.py), [`src/graph_rag_agent.py`](src/graph_rag_agent.py): CLI discovery & GraphRAG traversal prototypes.
* [`tests/test_graph_rag.py`](tests/test_graph_rag.py): Automated non-destructive `unittest` suite (13 tests).

---

## Setup and Quick Start

1. **Clone the repository:**
   ```bash
   git clone https://github.com/iAyon/AutoCLIO.git
   cd AutoCLIO
   ```

2. **Install dependencies** (use `requirements-ml.txt` for local BGE embeddings & ingestion scripts; `requirements.txt` is kept slim for cloud web runtimes):
   ```bash
   pip install -r requirements-ml.txt
   ```

3. **Rebuild the Knowledge Graph & OpenCypher exports (optional — prebuilt data is included):**
   ```bash
   python src/ingest_metadata.py
   python src/export_opencypher.py
   ```

4. **Run the verification suite:**
   ```bash
   python -m unittest -v tests/test_graph_rag.py
   ```

5. **Launch the Web Application:**
   ```bash
   python app.py
   ```
   Open `http://127.0.0.1:5000` in your browser, or run `python src/graph_rag_agent.py` to test the CLI GraphRAG flow.

---

## Next Milestones (Tracked in `docs/HANDOFF.md`)

1. Replace whole-file `mock_graph_nodes.json` writes with SQLite/Postgres/DynamoDB persistence and protect `/api/admin/*` with authentication.
2. Wire live Redivis, CLIO, Springshare LibGuides, and AWS Neptune API calls in place of simulated/curated payloads.
3. Connect `/api/summarize` to live OpenAI/Bedrock or local Ollama inference and unify web/CLI scoring logic.
