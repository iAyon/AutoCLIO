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


class TestAutoClioDSGraph(unittest.TestCase):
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
                if route == "/":
                    html = resp.data.decode("utf-8")
                    self.assertIn("Auto<span>ClioDS</span>", html)
                    self.assertIn("CLIO Data |", html)
                    self.assertNotIn("Columbia Library Knowledge Graph", html)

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
        eci_payload = json.loads(resp_eci.data)
        top_eci = eci_payload["top_match"]
        self.assertEqual(top_eci["id"], "open_india_election")
        self.assertEqual(top_eci["access_level"], "Open Access")
        self.assertIn("Election Data Guide", eci_payload["neptune_graph_context"].get("related_guides", []))

        resp_med = self.app.post("/api/search", json={"query": "medical bio-stats books by Rafael Irizarry in R"})
        self.assertEqual(resp_med.status_code, 200)
        med_payload = json.loads(resp_med.data)
        top_med = med_payload["top_match"]
        self.assertEqual(top_med["id"], "lg_datatools_med")
        self.assertEqual(top_med["type"], "Libguide")
        self.assertIn(
            "HCUP Healthcare Cost and Utilization Project",
            med_payload["neptune_graph_context"].get("mentioned_datasets", []),
        )

        resp_empty = self.app.post("/api/search", json={"query": "   "})
        self.assertEqual(resp_empty.status_code, 400)

    def test_search_low_confidence_rds_fallback(self):
        """Verify out-of-catalog verbose patron emails avoid false high confidence and trigger RDS fallback."""
        out_of_scope_query = (
            "We need full text articles via Elsevier ScienceDirect TDM API insttoken "
            "for retracted papers in our engineering course project."
        )
        resp = self.app.post("/api/search", json={"query": out_of_scope_query})
        self.assertEqual(resp.status_code, 200)
        payload = json.loads(resp.data)
        self.assertEqual(payload.get("confidence_status"), "low_confidence")
        self.assertTrue(payload.get("no_direct_match"))
        self.assertIsNotNone(payload.get("recommended_referral"))
        self.assertIn("subject-guides.html", payload["recommended_referral"]["url"])
        self.assertLess(payload["top_match"]["score"], payload["confidence_threshold"])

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
        """Test POST /api/feedback records votes for both Datasets and Libguides, returning 404 on unknown IDs."""
        data = load_graph_data()
        datasets = data.get("datasets", [])
        libguides = data.get("libguides", [])
        self.assertTrue(datasets)
        self.assertTrue(libguides)

        first_ds = datasets[0]["id"]
        before_ds_up = datasets[0].get("upvotes", 0)
        resp_ds = self.app.post("/api/feedback", json={"id": first_ds, "vote": "upvote"})
        self.assertEqual(resp_ds.status_code, 200)
        self.assertEqual(json.loads(resp_ds.data).get("upvotes"), before_ds_up + 1)

        first_lg = libguides[0]["id"]
        before_lg_up = libguides[0].get("upvotes", 0)
        resp_lg = self.app.post("/api/feedback", json={"id": first_lg, "vote": "upvote"})
        self.assertEqual(resp_lg.status_code, 200)
        self.assertEqual(json.loads(resp_lg.data).get("upvotes"), before_lg_up + 1)

        resp_down = self.app.post("/api/feedback", json={"id": first_ds, "vote": "downvote"})
        self.assertEqual(resp_down.status_code, 200)

        resp_missing = self.app.post("/api/feedback", json={"id": "nonexistent_id", "vote": "upvote"})
        self.assertEqual(resp_missing.status_code, 404)

    def test_graph_summarize_and_cypher_endpoints(self):
        """Test GET /api/graph includes Libguide/Program edges, plus /api/summarize and /api/admin/cypher."""
        resp_g = self.app.get("/api/graph")
        self.assertEqual(resp_g.status_code, 200)
        graph = json.loads(resp_g.data)
        self.assertIn("nodes", graph)
        self.assertIn("edges", graph)
        node_types = {n["type"] for n in graph["nodes"]}
        rel_types = {e["relationship"] for e in graph["edges"]}
        self.assertTrue({"Dataset", "Libguide", "Platform", "SubjectSpecialist", "AcademicProgram"}.issubset(node_types))
        self.assertTrue({"HOSTED_ON", "MANAGED_BY", "TARGETS_PROGRAM", "MENTIONS"}.issubset(rel_types))

        resp_sum = self.app.post("/api/summarize", json={"title": "HCUP", "description": "Hospital", "query": "hcup"})
        self.assertEqual(resp_sum.status_code, 200)
        self.assertIn("ai_summary", json.loads(resp_sum.data))

        resp_cyp = self.app.post("/api/admin/cypher", json={"query": "MATCH (n) RETURN n LIMIT 1;"})
        self.assertEqual(resp_cyp.status_code, 200)
        self.assertEqual(json.loads(resp_cyp.data)["status"], "success")

        resp_cyp_bad = self.app.post("/api/admin/cypher", json={"query": ""})
        self.assertEqual(resp_cyp_bad.status_code, 400)

    def test_admin_crud_datasets_and_libguides(self):
        """Test creating (including routing fields), listing, and deleting datasets and libguides."""
        bad_ds = self.app.post("/api/admin/datasets", json={"title": "Missing Desc"})
        self.assertEqual(bad_ds.status_code, 400)

        add_ds = self.app.post("/api/admin/datasets", json={
            "id": "unit_test_ds",
            "title": "Unit Test Dataset",
            "description": "Temporary synthetic validation dataset",
            "platform": "CLIO Catalog",
            "access_level": "Open Access",
            "manager": "QA",
            "url": "https://clio.columbia.edu/test",
            "index_key": "965DataGate",
            "project_permissions": "Public Access, UNI Login",
        })
        self.assertEqual(add_ds.status_code, 200)
        saved_ds = json.loads(add_ds.data)["dataset"]
        self.assertEqual(saved_ds["url"], "https://clio.columbia.edu/test")
        self.assertEqual(saved_ds["index_key"], "965DataGate")
        self.assertEqual(saved_ds["project_permissions"], ["Public Access", "UNI Login"])

        all_ds = json.loads(self.app.get("/api/admin/datasets").data)
        self.assertTrue(any(d["id"] == "unit_test_ds" for d in all_ds))

        del_ds = self.app.delete("/api/admin/datasets/unit_test_ds")
        self.assertEqual(del_ds.status_code, 200)

        add_lg = self.app.post("/api/admin/libguides", json={
            "id": "unit_test_lg",
            "title": "Unit Test Libguide",
            "description": "Temporary validation guide",
            "program": "QA",
            "url": "https://guides.library.columbia.edu/test",
        })
        self.assertEqual(add_lg.status_code, 200)
        self.assertEqual(json.loads(add_lg.data)["libguide"]["url"], "https://guides.library.columbia.edu/test")
        all_lg = json.loads(self.app.get("/api/admin/libguides").data)
        self.assertTrue(any(l["id"] == "unit_test_lg" for l in all_lg))

        del_lg = self.app.delete("/api/admin/libguides/unit_test_lg")
        self.assertEqual(del_lg.status_code, 200)

    def test_admin_ingest_preserves_rlhf_votes(self):
        """Test POST /api/admin/ingest preserves existing dataset RLHF vote counts."""
        self.app.post("/api/feedback", json={"id": "cdp_hcup", "vote": "upvote"})
        before = next(d for d in load_graph_data()["datasets"] if d["id"] == "cdp_hcup")["upvotes"]
        resp = self.app.post("/api/admin/ingest")
        self.assertEqual(resp.status_code, 200)
        after = next(d for d in load_graph_data()["datasets"] if d["id"] == "cdp_hcup")["upvotes"]
        self.assertEqual(after, before)

    def test_admin_auth_enforcement(self):
        """Verify ADMIN_API_KEY enforces X-Admin-Key on mutating admin routes while leaving GET reads open."""
        prev_key = os.environ.get("ADMIN_API_KEY")
        os.environ["ADMIN_API_KEY"] = "secret-test-key"
        try:
            self.assertEqual(self.app.get("/api/admin/datasets").status_code, 200)
            self.assertEqual(self.app.post("/api/admin/datasets", json={"title": "A", "description": "B"}).status_code, 401)
            self.assertEqual(self.app.delete("/api/admin/datasets/cdp_hcup").status_code, 401)
            self.assertEqual(self.app.post("/api/admin/ingest").status_code, 401)

            ok = self.app.post(
                "/api/admin/datasets",
                json={"id": "auth_tmp_ds", "title": "Auth DS", "description": "Authorized add"},
                headers={"X-Admin-Key": "secret-test-key"},
            )
            self.assertEqual(ok.status_code, 200)
            del_ok = self.app.delete("/api/admin/datasets/auth_tmp_ds", headers={"X-Admin-Key": "secret-test-key"})
            self.assertEqual(del_ok.status_code, 200)
        finally:
            if prev_key is None:
                os.environ.pop("ADMIN_API_KEY", None)
            else:
                os.environ["ADMIN_API_KEY"] = prev_key

    def test_opencypher_export_files_consistent(self):
        """Verify exported OpenCypher CSVs exist and match mock_graph_nodes.json counts."""
        graph_data = load_graph_data()
        opencypher_dir = os.path.join(os.path.dirname(DATA_PATH), "opencypher")
        for fname in ("datasets.csv", "libguides.csv", "platforms.csv", "specialists.csv", "programs.csv", "edges.csv", "seed_graph.cypher"):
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
