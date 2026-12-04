# AutoCLIO Knowledge Graph Ontology

This document defines the Knowledge Graph schema for the **AutoCLIO** (Columbia Library Data Discovery) project, adapted from the AutoClimDS architecture.

## Nodes (Entities)

* **Dataset:** Represents a specific collection of data.
  * *Properties:* `id`, `title`, `description`, `platform`, `access_level` (`Open Access`, `Columbia-Licensed`, `Restricted`), `manager`, `language`, `url`, `index_key`, `project_permissions`, `upvotes`, `downvotes`, `embedding` (384-d `BAAI/bge-small-en-v1.5` vector).
* **Libguide:** Represents a curated research guide created by a librarian or subject specialist.
  * *Properties:* `id`, `title`, `description`, `program`, `url`, `language`, `key_sections`, `mentions_datasets`, `upvotes`, `downvotes`, `embedding` (384-d vector).
* **Platform:** The hosting environment for the dataset.
  * *Properties:* `id`, `name` (e.g., `"CLIO Catalog"`, `"CLIO AI Enhanced Repository"`, `"Redivis (Columbia Data Platform)"`, `"Open Source Repository"`).
* **SubjectSpecialist:** The librarian or data administrator responsible for a collection.
  * *Properties:* `id`, `name` *(planned production fields: `email`, `role`)*.
* **AcademicProgram:** The specific school or program the data/guide is relevant to.
  * *Properties:* `id`, `name` (e.g., `"SIPA MPA-ESP"`, `"Medical Campus"`, `"Political Science & CPRC"`).

## Relationships (Edges)

| Relationship | Status in Exporter & UI (`export_opencypher.py` / `/api/graph`) | Notes |
| :--- | :--- | :--- |
| `(Dataset)-[:HOSTED_ON]->(Platform)` | **Implemented** | Exported to `data/opencypher/edges.csv`, `seed_graph.cypher`, and `/api/graph`. |
| `(Dataset)-[:MANAGED_BY]->(SubjectSpecialist)` | **Implemented** | Exported to `data/opencypher/edges.csv`, `seed_graph.cypher`, and `/api/graph`. |
| `(Libguide)-[:TARGETS_PROGRAM]->(AcademicProgram)` | **Implemented** | Links Libguides to `programs.csv` (`AcademicProgram` nodes). |
| `(Libguide)-[:MENTIONS]->(Dataset)` | **Implemented** | Populated from `mentions_datasets` on Libguide records. |
| `(Libguide)-[:CREATED_BY]->(SubjectSpecialist)` | **Planned** | Defined in Cypher query templates (`src/neptune_client.py`); author field not yet populated on Libguide records. |
| `(Dataset)-[:RELEVANT_TO]->(AcademicProgram)` | **Planned** | Defined in ontology; awaiting program tagging on Datasets. |
