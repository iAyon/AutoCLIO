import json
import os

class NeptuneGraphClient:
    """
    Client for interacting with AWS Neptune / OpenCypher Graph Database.
    Supports Cypher query construction and GraphRAG neighborhood retrieval.
    """
    def __init__(self, endpoint_url: str = None):
        self.endpoint_url = endpoint_url or os.getenv("NEPTUNE_ENDPOINT", "https://your-neptune-cluster.cluster-xyz.us-east-1.neptune.amazonaws.com:8182")

    def build_traversal_query(self, entity_id: str, label: str) -> str:
        """
        Builds a 1-hop / 2-hop OpenCypher query to fetch the full graph context around an entity.
        """
        if label == "Dataset":
            return f"""
            MATCH (d:Dataset {{id: '{entity_id}'}})
            OPTIONAL MATCH (d)-[:HOSTED_ON]->(p:Platform)
            OPTIONAL MATCH (d)-[:MANAGED_BY]->(s:SubjectSpecialist)
            OPTIONAL MATCH (lg:Libguide)-[:MENTIONS]->(d)
            RETURN d.title AS title, d.access_level AS access_level, p.name AS platform, s.name AS manager, collect(lg.title) AS related_guides;
            """
        elif label == "Libguide":
            return f"""
            MATCH (lg:Libguide {{id: '{entity_id}'}})
            OPTIONAL MATCH (lg)-[:TARGETS_PROGRAM]->(prg:AcademicProgram)
            OPTIONAL MATCH (lg)-[:CREATED_BY]->(s:SubjectSpecialist)
            OPTIONAL MATCH (lg)-[:MENTIONS]->(d:Dataset)
            RETURN lg.title AS title, lg.program AS program, s.name AS author, collect(d.title) AS mentioned_datasets;
            """
        return ""

    def simulate_neptune_response(self, entity_id: str, graph_data: dict) -> dict:
        """
        Simulates AWS Neptune Cypher execution using local mock graph data for offline verification,
        resolving 1-hop MENTIONS neighbors for both datasets and libguides.
        """
        datasets = graph_data.get("datasets", [])
        libguides = graph_data.get("libguides", [])
        ds_title_by_id = {d["id"]: d.get("title") for d in datasets}

        for ds in datasets:
            if ds["id"] == entity_id:
                related_guides = [
                    lg.get("title")
                    for lg in libguides
                    if entity_id in lg.get("mentions_datasets", [])
                ]
                return {
                    "entity_id": entity_id,
                    "type": "Dataset",
                    "title": ds.get("title"),
                    "access_level": ds.get("access_level"),
                    "platform": ds.get("platform"),
                    "manager": ds.get("manager"),
                    "related_guides": related_guides,
                    "cypher_query": self.build_traversal_query(entity_id, "Dataset").strip()
                }
        for lg in libguides:
            if lg["id"] == entity_id:
                mentioned_datasets = [
                    ds_title_by_id[ds_id]
                    for ds_id in lg.get("mentions_datasets", [])
                    if ds_id in ds_title_by_id
                ]
                return {
                    "entity_id": entity_id,
                    "type": "Libguide",
                    "title": lg.get("title"),
                    "program": lg.get("program"),
                    "mentioned_datasets": mentioned_datasets,
                    "cypher_query": self.build_traversal_query(entity_id, "Libguide").strip()
                }
        return {}
