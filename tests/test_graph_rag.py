import csv
import json
import os
import unittest

from app import (
    DATA_PATH,
    FallbackEmbeddingModel,
    app,
    compute_hybrid_score,
    extract_query_keywords,
    get_embedding_model,
    load_graph_data,
)


class TestColumbiaLibraryGraph(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """Snapshot mock_graph_nodes.json so tests never leave dirty votes or CRUD mutations."""
        with open(DATA_PATH, "r", encoding="utf-8") as f:
            cls._original_data = f.read()

    @classmethod
    def tearDownClass(cls):
        with open(DATA_PATH, "w", encoding="utf-8") as f:
            f.write(cls._original_data)

    def setUp(self):
        self.app = app.test_client()
        self.app.testing = True

    def test_frontend_static_assets(self):
        """Test web UI entrypoint and static assets are served cleanly."""
        for route in ("/", "/styles.css", "/app.js"):
            with self.app.get(route) as resp:
                self.assertEqual(resp.status_code, 200, f"Failed route {route}")
                self.assertGreater(len(resp.data), 100)

    def test_stats_endpoint(self):
        """Test GET /api/stats returns online status and valid counters."""
        response = self.app.get("/api/stats")
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertEqual(data.get("status"), "online")
        self.assertEqual(data.get("embedding_model"), "BAAI/bge-small-en-v1.5")
        self.assertGreater(data.get("total_datasets", 0), 0)
        self.assertGreater(data.get("total_libguides", 0), 0)
        self.assertGreater(data.get("restricted_datasets", 0), 0)

    def test_compute_mode_toggle(self):
        """Test GET/POST /api/compute switches mode and rejects unknown modes."""
        orig = json.loads(self.app.get("/api/compute").data)["compute_mode"]
        alt = "Local Compute LLM (Ollama / Llama 3)"
        try:
            res = self.app.post("/api/compute", json={"mode": alt})
            self.assertEqual(res.status_code, 200)
            self.assertEqual(json.loads(res.data)["compute_mode"], alt)

            bad = self.app.post("/api/compute", json={"mode": "Invalid Engine"})
            self.assertEqual(json.loads(bad.data)["compute_mode"], alt)
        finally:
            self.app.post("/api/compute", json={"mode": orig})

    def test_search_restricted_datasets_and_routing(self):
        """Test POST /api/search flags Restricted Redivis datasets with manager metadata."""
        cases = [
            ("Where can I find IPUMS census microdata for 1790 to 1950?", "IPUMS", "Jeremiah & Ashley"),
            ("I need L2 voter registration records on Redivis", "L2", "Jeremiah & Ashley"),
            ("HCUP hospital inpatient cost utilization dataset", "HCUP", "Jeremiah"),
        ]
        for query, title_substr, manager_substr in cases:
            resp = self.app.post("/api/search", json={"query": query})
            self.assertEqual(resp.status_code, 200)
            data = json.loads(resp.data)
            top = data.get("top_match")
            self.assertIsNotNone(top)
            self.assertIn(title_substr, top["title"])
            self.assertEqual(top["access_level"], "Restricted")
            self.assertIn(manager_substr, top.get("manager", ""))
            self.assertTrue(top.get("url"))

    def test_search_open_and_libguide_queries(self):
        """Test open-access and Libguide semantic queries plus empty-query validation."""
        resp_eci = self.app.post("/api/search", json={"query": "I want election data for 2024 India Lok Sabha"})
        self.assertEqual(resp_eci.status_code, 200)
        top_eci = json.loads(resp_eci.data)["top_match"]
        self.assertEqual(top_eci["id"], "open_india_election")
        self.assertEqual(top_eci["access_level"], "Open Access")

        resp_med = self.app.post("/api/search", json={"query": "medical bio-stats books by Rafael Irizarry in R"})
        self.assertEqual(resp_med.status_code, 200)
        top_med = json.loads(resp_med.data)["top_match"]
        self.assertEqual(top_med["id"], "lg_datatools_med")
        self.assertEqual(top_med["type"], "Libguide")

        resp_empty = self.app.post("/api/search", json={"query": "   "})
        self.assertEqual(resp_empty.status_code, 400)

    def test_rlhf_bounded_safety_cap(self):
        """Verify RLHF feedback is strictly bounded to [-0.04, +0.04] per dataset."""
        query = "India voter data 2024"
        tokens = extract_query_keywords(query)
        q_vec = get_embedding_model().encode(
            "Represent this sentence for searching relevant passages: " + query
        ).tolist()

        fake_item_0 = {"title": "Neutral Dataset", "description": "Unrelated topic", "embedding": q_vec, "upvotes": 0, "downvotes": 0}
        fake_item_up = {**fake_item_0, "upvotes": 500, "downvotes": 0}
        fake_item_dn = {**fake_item_0, "upvotes": 0, "downvotes": 500}

        # Use a vector orthogonal-ish or scaled check via raw comparison
        dummy_vec = [0.5] + [0.0] * (len(q_vec) - 1)
        fake_item_0["embedding"] = dummy_vec
        fake_item_up["embedding"] = dummy_vec
        fake_item_dn["embedding"] = dummy_vec

        score_0, _ = compute_hybrid_score(tokens, q_vec, fake_item_0)
        score_up, _ = compute_hybrid_score(tokens, q_vec, fake_item_up)
        score_dn, _ = compute_hybrid_score(tokens, q_vec, fake_item_dn)

        self.assertAlmostEqual(score_up - score_0, 0.04, places=4)
        self.assertAlmostEqual(score_0 - score_dn, 0.04, places=4)

    def test_feedback_endpoint(self):
        """Test POST /api/feedback records dataset votes and returns 404 for unknown/libguide IDs."""
        data = load_graph_data()
        datasets = data.get("datasets", [])
        self.assertTrue(datasets)
        first_id = datasets[0]["id"]
        before_up = datasets[0].get("upvotes", 0)

        resp = self.app.post("/api/feedback", json={"id": first_id, "vote": "upvote"})
        self.assertEqual(resp.status_code, 200)
        resp_data = json.loads(resp.data)
        self.assertEqual(resp_data.get("status"), "success")
        self.assertEqual(resp_data.get("upvotes"), before_up + 1)

        resp_down = self.app.post("/api/feedback", json={"id": first_id, "vote": "downvote"})
        self.assertEqual(resp_down.status_code, 200)

        resp_missing = self.app.post("/api/feedback", json={"id": "nonexistent_id", "vote": "upvote"})
        self.assertEqual(resp_missing.status_code, 404)

    def test_graph_summarize_and_cypher_endpoints(self):
        """Test GET /api/graph, POST /api/summarize, and POST /api/admin/cypher."""
        resp_g = self.app.get("/api/graph")
        self.assertEqual(resp_g.status_code, 200)
        graph = json.loads(resp_g.data)
        self.assertIn("nodes", graph)
        self.assertIn("edges", graph)
        self.assertGreater(len(graph["nodes"]), 0)
        self.assertGreater(len(graph["edges"]), 0)

        resp_sum = self.app.post("/api/summarize", json={"title": "HCUP", "description": "Hospital", "query": "hcup"})
        self.assertEqual(resp_sum.status_code, 200)
        self.assertIn("ai_summary", json.loads(resp_sum.data))

        resp_cyp = self.app.post("/api/admin/cypher", json={"query": "MATCH (n) RETURN n LIMIT 1;"})
        self.assertEqual(resp_cyp.status_code, 200)
        self.assertEqual(json.loads(resp_cyp.data)["status"], "success")

        resp_cyp_bad = self.app.post("/api/admin/cypher", json={"query": ""})
        self.assertEqual(resp_cyp_bad.status_code, 400)

    def test_admin_crud_datasets_and_libguides(self):
        """Test creating, listing, and deleting datasets and libguides via Admin API."""
        bad_ds = self.app.post("/api/admin/datasets", json={"title": "Missing Desc"})
        self.assertEqual(bad_ds.status_code, 400)

        add_ds = self.app.post("/api/admin/datasets", json={
            "id": "unit_test_ds",
            "title": "Unit Test Dataset",
            "description": "Temporary synthetic validation dataset",
            "platform": "CLIO Catalog",
            "access_level": "Open Access",
            "manager": "QA",
        })
        self.assertEqual(add_ds.status_code, 200)
        all_ds = json.loads(self.app.get("/api/admin/datasets").data)
        self.assertTrue(any(d["id"] == "unit_test_ds" for d in all_ds))

        del_ds = self.app.delete("/api/admin/datasets/unit_test_ds")
        self.assertEqual(del_ds.status_code, 200)

        add_lg = self.app.post("/api/admin/libguides", json={
            "id": "unit_test_lg",
            "title": "Unit Test Libguide",
            "description": "Temporary validation guide",
            "program": "QA",
        })
        self.assertEqual(add_lg.status_code, 200)
        all_lg = json.loads(self.app.get("/api/admin/libguides").data)
        self.assertTrue(any(l["id"] == "unit_test_lg" for l in all_lg))

        del_lg = self.app.delete("/api/admin/libguides/unit_test_lg")
        self.assertEqual(del_lg.status_code, 200)

    def test_opencypher_export_files_consistent(self):
        """Verify exported OpenCypher CSVs exist and match mock_graph_nodes.json counts."""
        graph_data = load_graph_data()
        opencypher_dir = os.path.join(os.path.dirname(DATA_PATH), "opencypher")
        for fname in ("datasets.csv", "libguides.csv", "platforms.csv", "specialists.csv", "edges.csv", "seed_graph.cypher"):
            self.assertTrue(os.path.exists(os.path.join(opencypher_dir, fname)), f"Missing {fname}")

        with open(os.path.join(opencypher_dir, "datasets.csv"), "r", encoding="utf-8") as f:
            ds_rows = list(csv.reader(f))
        with open(os.path.join(opencypher_dir, "libguides.csv"), "r", encoding="utf-8") as f:
            lg_rows = list(csv.reader(f))

        self.assertEqual(len(ds_rows) - 1, len(graph_data["datasets"]))
        self.assertEqual(len(lg_rows) - 1, len(graph_data["libguides"]))

    def test_fallback_embedding_model(self):
        """Verify FallbackEmbeddingModel returns normalized 384-d vectors when transformer is unavailable."""
        fb = FallbackEmbeddingModel()
        vec = fb.encode("election voter microdata")
        self.assertEqual(vec.shape, (384,))
        batch = fb.encode(["hcup hospital", "census ipums"])
        self.assertEqual(batch.shape, (2, 384))


if __name__ == "__main__":
    unittest.main()
