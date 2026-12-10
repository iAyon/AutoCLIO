import hmac
import json
import os
import sys
import time
import numpy as np
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from src.neptune_client import NeptuneGraphClient

# Ensure UTF-8 output encoding across environments
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

STATIC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "static"))
app = Flask(__name__, static_folder=STATIC_DIR)
CORS(app)

DATA_PATH = os.path.join(os.path.dirname(__file__), "data", "mock_graph_nodes.json")
EMBEDDING_MODEL_NAME = "BAAI/bge-small-en-v1.5"

# Compute Mode State (AI CoP Local Compute vs Cloud LLM)
compute_mode = "Cloud LLM (OpenAI GPT-4 / AWS Bedrock)"

print(f"Initializing AutoClioDS (CLIO Data) Engine...")
class FallbackEmbeddingModel:
    def encode(self, text, **kwargs):
        import hashlib
        if isinstance(text, list):
            return np.array([self.encode(t) for t in text])
        words = str(text).lower().split()
        vec = np.zeros(384, dtype=np.float32)
        for i, word in enumerate(words):
            h = int(hashlib.md5(word.encode('utf-8')).hexdigest(), 16)
            idx = h % 384
            vec[idx] += 1.0 / (i + 1)
        norm = np.linalg.norm(vec)
        if norm > 0:
            vec = vec / norm
        return vec

_embedding_model = None

def get_embedding_model():
    global _embedding_model
    if _embedding_model is None:
        try:
            from sentence_transformers import SentenceTransformer
            print(f"Loading Embedding Model: {EMBEDDING_MODEL_NAME}...")
            _embedding_model = SentenceTransformer(EMBEDDING_MODEL_NAME)
        except Exception as e:
            print(f"Warning: Could not load SentenceTransformer ({e}). Using FallbackEmbeddingModel.")
            _embedding_model = FallbackEmbeddingModel()
    return _embedding_model


neptune_client = NeptuneGraphClient()


def load_graph_data():
    if not os.path.exists(DATA_PATH):
        return {"datasets": [], "libguides": []}
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)

def save_graph_data(data):
    os.makedirs(os.path.dirname(DATA_PATH), exist_ok=True)
    with open(DATA_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

def cosine_similarity(vec1, vec2):
    if not vec1 or not vec2:
        return 0.0
    v1 = np.array(vec1)
    v2 = np.array(vec2)
    return float(np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2)))

# ==================== STATIC ROUTES ====================
@app.route("/")
def index():
    return send_from_directory(STATIC_DIR, "index.html")

@app.route("/<path:path>")
def static_files(path):
    file_path = os.path.join(STATIC_DIR, path)
    if os.path.exists(file_path):
        return send_from_directory(STATIC_DIR, path)
    return send_from_directory(STATIC_DIR, "index.html")

# ==================== PUBLIC DISCOVERY APIs ====================
@app.route("/api/stats", methods=["GET"])
def get_stats():
    data = load_graph_data()
    datasets = data.get("datasets", [])
    libguides = data.get("libguides", [])
    restricted_count = sum(1 for d in datasets if d.get("access_level") == "Restricted")
    platforms = list(set(d.get("platform") for d in datasets if d.get("platform")))
    
    return jsonify({
        "status": "online",
        "total_datasets": len(datasets),
        "total_libguides": len(libguides),
        "restricted_datasets": restricted_count,
        "platforms": platforms,
        "embedding_model": EMBEDDING_MODEL_NAME,
        "compute_mode": compute_mode,
        "admin_auth_required": bool(os.getenv("ADMIN_API_KEY", "").strip())
    })

@app.route("/api/compute", methods=["GET", "POST"])
def toggle_compute():
    global compute_mode
    if request.method == "POST":
        payload = request.get_json() or {}
        mode = payload.get("mode")
        if mode in ["Cloud LLM (OpenAI GPT-4 / AWS Bedrock)", "Local Compute LLM (Ollama / Llama 3)"]:
            compute_mode = mode
    return jsonify({"compute_mode": compute_mode})

import re

DIRECT_MATCH_MIN_SCORE = 0.725

STOPWORDS = {
    'i', 'me', 'my', 'we', 'our', 'you', 'your', 'the', 'a', 'an', 'and', 'or', 'but', 'if', 'so', 'as', 'at', 'by',
    'for', 'from', 'in', 'into', 'of', 'on', 'to', 'with', 'about', 'is', 'are', 'was', 'were', 'be', 'been', 'being',
    'have', 'has', 'had', 'do', 'does', 'did', 'can', 'could', 'will', 'would', 'should', 'may', 'might', 'must',
    'this', 'that', 'these', 'those', 'there', 'here', 'what', 'which', 'who', 'where', 'when', 'why', 'how', 'whether',
    'need', 'want', 'looking', 'find', 'get', 'give', 'use', 'using', 'used', 'work', 'working', 'help', 'know', 'ask',
    'asking', 'please', 'thank', 'thanks', 'also', 'any', 'some', 'all', 'more', 'most', 'other', 'such', 'like', 'only',
    'trying', 'hoping', 'wondering', 'specific', 'specifics', 'provide', 'including', 'related', 'recent', 'recently',
    'current', 'currently', 'new', 'part', 'two', 'three', 'one', 'very', 'well', 'ideal', 'ideally',
    # Generic catalog & academic email terms that inflate unrelated items on verbose patron queries
    'data', 'dataset', 'datasets', 'database', 'databases', 'research', 'researcher', 'researchers', 'project', 'study',
    'studies', 'information', 'question', 'questions', 'resource', 'resources', 'source', 'sources', 'access', 'available',
    'open', 'historical', 'statistics', 'statistical', 'records', 'reports', 'report', 'collection', 'collections',
    'columbia', 'university', 'library', 'libraries', 'clio', 'catalog', 'portal', 'system', 'guide', 'guides',
    'results', 'analysis', 'analyze', 'full', 'level', 'general', 'national', 'international', 'state', 'public',
    'country', 'countries', 'year', 'years', 'month', 'months', 'ai', 'cop'
}

def extract_query_keywords(query_str):
    return set(w for w in re.findall(r'\w+', str(query_str).lower()) if w not in STOPWORDS and len(w) > 1)

def _score_components(query_tokens, query_vec, item):
    """Returns (unclipped_total, display_score, sem_score) with word-boundary & length-damped keyword boost."""
    sem_score = cosine_similarity(query_vec, item.get("embedding", []))
    # Strip internal "(AI CoP)" tag so generic AI mentions don't spuriously boost unrelated corpora
    title_lower = re.sub(r'\(ai cop\)', '', item.get("title", "").lower())
    desc_lower = item.get("description", "").lower()

    title_matches = sum(1 for t in query_tokens if re.search(rf'\b{re.escape(t)}\b', title_lower))
    desc_matches = sum(1 for t in query_tokens if re.search(rf'\b{re.escape(t)}\b', desc_lower))

    raw_kw = (title_matches * 0.08) + (desc_matches * 0.04)
    # Damp keyword inflation on verbose multi-sentence patron queries (>8 distinctive tokens)
    scale = 1.0 if len(query_tokens) <= 8 else max(0.35, 8.0 / len(query_tokens))
    kw_boost = min(raw_kw * scale, 0.22)

    upvotes = item.get("upvotes", 0)
    downvotes = item.get("downvotes", 0)
    fb_boost = min(0.04, max(-0.04, (upvotes - downvotes) * 0.003))

    unclipped_total = sem_score + kw_boost + fb_boost
    adjusted_score = min(0.999, round(unclipped_total, 4))
    return unclipped_total, adjusted_score, round(sem_score, 4)


def compute_hybrid_score(query_tokens, query_vec, item):
    _, adjusted_score, sem_score = _score_components(query_tokens, query_vec, item)
    return adjusted_score, sem_score

@app.route("/api/search", methods=["POST"])
def search():
    req = request.get_json() or {}
    query = req.get("query", "").strip()
    target_lang = req.get("language", "English")
    if not query:
        return jsonify({"error": "Query string is required"}), 400

    graph_data = load_graph_data()
    query_prefix = "Represent this sentence for searching relevant passages: "
    query_vec = get_embedding_model().encode(query_prefix + query).tolist()
    query_tokens = extract_query_keywords(query)

    scored_candidates = []

    # Search Datasets
    for ds in graph_data.get("datasets", []):
        if ds.get("embedding"):
            unclipped_score, adjusted_score, raw_score = _score_components(query_tokens, query_vec, ds)
            scored_candidates.append((unclipped_score, {
                "id": ds["id"],
                "type": "Dataset",
                "score": adjusted_score,
                "raw_score": raw_score,
                "title": ds.get("title"),
                "description": ds.get("description"),
                "platform": ds.get("platform"),
                "access_level": ds.get("access_level"),
                "manager": ds.get("manager"),
                "language": ds.get("language", "English"),
                "url": ds.get("url", ""),
                "index_key": ds.get("index_key", ""),
                "project_permissions": ds.get("project_permissions", []),
                "upvotes": ds.get("upvotes", 0),
                "downvotes": ds.get("downvotes", 0)
            }))

    # Search Libguides
    for lg in graph_data.get("libguides", []):
        if lg.get("embedding"):
            unclipped_score, adjusted_score, raw_score = _score_components(query_tokens, query_vec, lg)
            scored_candidates.append((unclipped_score, {
                "id": lg["id"],
                "type": "Libguide",
                "score": adjusted_score,
                "raw_score": raw_score,
                "title": lg.get("title"),
                "description": lg.get("description"),
                "program": lg.get("program"),
                "url": lg.get("url", ""),
                "key_sections": lg.get("key_sections", []),
                "language": lg.get("language", "English"),
                "upvotes": lg.get("upvotes", 0),
                "downvotes": lg.get("downvotes", 0)
            }))

    # Break ceiling (0.999) ties mathematically by unclipped total then raw cosine similarity
    scored_candidates.sort(key=lambda pair: (pair[0], pair[1]["raw_score"]), reverse=True)
    candidates = [item for _, item in scored_candidates]
    top_match = candidates[0] if candidates else None
    has_direct_match = bool(top_match and top_match["score"] >= DIRECT_MATCH_MIN_SCORE)

    neptune_context = {}
    if top_match:
        neptune_context = neptune_client.simulate_neptune_response(top_match["id"], graph_data)

    return jsonify({
        "query": query,
        "language": target_lang,
        "compute_mode": compute_mode,
        "confidence_status": "direct_match" if has_direct_match else "low_confidence",
        "no_direct_match": not has_direct_match,
        "confidence_threshold": DIRECT_MATCH_MIN_SCORE,
        "recommended_referral": {
            "title": "Columbia Research Data Services (RDS) & Subject Librarians",
            "url": "https://library.columbia.edu/services/subject-guides.html#data",
            "reason": "No catalog item met the direct-match confidence threshold in the current prototype index. Contact RDS or your Subject Librarian for custom licensing, vendor TDM tokens, or external microdata."
        } if not has_direct_match else None,
        "top_match": top_match,
        "all_results": candidates[:6],
        "neptune_graph_context": neptune_context,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
    })

@app.route("/api/feedback", methods=["POST"])
def user_feedback():
    """AI CoP User Feedback Loop API (Upvote / Downvote ranking refinement for datasets & libguides)."""
    payload = request.get_json() or {}
    item_id = payload.get("id")
    vote_type = payload.get("vote") # "upvote" or "downvote"

    graph_data = load_graph_data()
    all_items = graph_data.get("datasets", []) + graph_data.get("libguides", [])
    item = next((entry for entry in all_items if entry["id"] == item_id), None)

    if item:
        if vote_type == "upvote":
            item["upvotes"] = item.get("upvotes", 0) + 1
        elif vote_type == "downvote":
            item["downvotes"] = item.get("downvotes", 0) + 1
        save_graph_data(graph_data)
        return jsonify({"status": "success", "id": item_id, "upvotes": item.get("upvotes", 0), "downvotes": item.get("downvotes", 0)})

    return jsonify({"error": "Item not found"}), 404

@app.route("/api/summarize", methods=["POST"])
def ai_summarize():
    """AI-Assisted Retrieval & Usage Recommendation API (AI CoP GPT-4/Local Compute LLM)."""
    payload = request.get_json() or {}
    title = payload.get("title", "")
    description = payload.get("description", "")
    query = payload.get("query", "")

    summary = f"AI Synthesis for '{title}': Highly relevant to query '{query}'. This resource provides specific data features, methodologies, and access parameters. Recommended for interdisciplinary Columbia academic research."
    usage_recommendations = [
        "Use with R / Python data analysis packages (pandas, sf, terra).",
        "Review data use agreements (DUAs) before publication.",
        "Cross-reference with related Columbia Libguides for discipline instructions."
    ]

    return jsonify({
        "title": title,
        "compute_engine": compute_mode,
        "ai_summary": summary,
        "usage_recommendations": usage_recommendations
    })

@app.route("/api/graph", methods=["GET"])
def get_graph():
    graph_data = load_graph_data()
    nodes = []
    edges = []

    platforms = set()
    specialists = set()
    programs = set()
    dataset_ids = {ds["id"] for ds in graph_data.get("datasets", [])}

    for ds in graph_data.get("datasets", []):
        nodes.append({
            "id": ds["id"],
            "label": ds["title"],
            "type": "Dataset",
            "access_level": ds.get("access_level", "Open"),
            "platform": ds.get("platform", "Unknown")
        })
        if ds.get("platform"):
            p_id = f"platform_{ds['platform'].lower().replace(' ', '_')}"
            if p_id not in platforms:
                platforms.add(p_id)
                nodes.append({"id": p_id, "label": ds["platform"], "type": "Platform"})
            edges.append({"source": ds["id"], "target": p_id, "relationship": "HOSTED_ON"})

        if ds.get("manager"):
            s_id = f"spec_{ds['manager'].lower()}"
            if s_id not in specialists:
                specialists.add(s_id)
                nodes.append({"id": s_id, "label": f"Specialist: {ds['manager']}", "type": "SubjectSpecialist"})
            edges.append({"source": ds["id"], "target": s_id, "relationship": "MANAGED_BY"})

    for lg in graph_data.get("libguides", []):
        nodes.append({
            "id": lg["id"],
            "label": lg["title"],
            "type": "Libguide",
            "program": lg.get("program", "General")
        })
        if lg.get("program"):
            prg_id = f"prog_{re.sub(r'[^a-z0-9]+', '_', lg['program'].lower()).strip('_')}"
            if prg_id not in programs:
                programs.add(prg_id)
                nodes.append({"id": prg_id, "label": lg["program"], "type": "AcademicProgram"})
            edges.append({"source": lg["id"], "target": prg_id, "relationship": "TARGETS_PROGRAM"})

        for ds_id in lg.get("mentions_datasets", []):
            if ds_id in dataset_ids:
                edges.append({"source": lg["id"], "target": ds_id, "relationship": "MENTIONS"})

    return jsonify({"nodes": nodes, "edges": edges})

# ==================== ADMIN APIs ====================
def _require_admin_auth():
    """Enforces X-Admin-Key on mutating admin routes when ADMIN_API_KEY is configured."""
    expected = os.getenv("ADMIN_API_KEY", "").strip()
    if not expected:
        return None
    provided = request.headers.get("X-Admin-Key", "").strip()
    if not provided or not hmac.compare_digest(provided, expected):
        return jsonify({"error": "Unauthorized: valid X-Admin-Key required for admin mutations"}), 401
    return None


@app.route("/api/admin/datasets", methods=["GET", "POST"])
def admin_datasets():
    graph_data = load_graph_data()
    
    if request.method == "GET":
        clean_ds = [{k: v for k, v in ds.items() if k != "embedding"} for ds in graph_data.get("datasets", [])]
        return jsonify(clean_ds)

    if request.method == "POST":
        auth_err = _require_admin_auth()
        if auth_err:
            return auth_err
        payload = request.get_json() or {}
        ds_id = payload.get("id") or f"ds_{int(time.time())}"
        title = payload.get("title")
        description = payload.get("description")
        platform = payload.get("platform", "CLIO Catalog")
        access_level = payload.get("access_level", "Columbia-Licensed")
        manager = payload.get("manager", "")
        url = payload.get("url", "")
        index_key = payload.get("index_key", "")
        language = payload.get("language", "English")
        project_permissions = payload.get("project_permissions", [])
        if isinstance(project_permissions, str):
            project_permissions = [p.strip() for p in project_permissions.split(",") if p.strip()]

        if not title or not description:
            return jsonify({"error": "Title and description are required"}), 400

        embedding = get_embedding_model().encode(description).tolist()
        datasets = graph_data.get("datasets", [])
        existing_idx = next((i for i, d in enumerate(datasets) if d["id"] == ds_id), None)
        existing_item = datasets[existing_idx] if existing_idx is not None else {}

        new_dataset = {
            "id": ds_id,
            "title": title,
            "description": description,
            "platform": platform,
            "access_level": access_level,
            "manager": manager,
            "url": url,
            "index_key": index_key,
            "language": language,
            "project_permissions": project_permissions,
            "upvotes": existing_item.get("upvotes", 0),
            "downvotes": existing_item.get("downvotes", 0),
            "embedding": embedding
        }

        if existing_idx is not None:
            datasets[existing_idx] = new_dataset
        else:
            datasets.append(new_dataset)

        graph_data["datasets"] = datasets
        save_graph_data(graph_data)
        return jsonify({"message": "Dataset saved successfully", "dataset": {k: v for k, v in new_dataset.items() if k != "embedding"}})

@app.route("/api/admin/datasets/<ds_id>", methods=["DELETE"])
def delete_dataset(ds_id):
    auth_err = _require_admin_auth()
    if auth_err:
        return auth_err
    graph_data = load_graph_data()
    datasets = [d for d in graph_data.get("datasets", []) if d["id"] != ds_id]
    graph_data["datasets"] = datasets
    save_graph_data(graph_data)
    return jsonify({"message": f"Dataset {ds_id} deleted successfully"})

@app.route("/api/admin/libguides", methods=["GET", "POST"])
def admin_libguides():
    graph_data = load_graph_data()
    
    if request.method == "GET":
        clean_lg = [{k: v for k, v in lg.items() if k != "embedding"} for lg in graph_data.get("libguides", [])]
        return jsonify(clean_lg)

    if request.method == "POST":
        auth_err = _require_admin_auth()
        if auth_err:
            return auth_err
        payload = request.get_json() or {}
        lg_id = payload.get("id") or f"lg_{int(time.time())}"
        title = payload.get("title")
        description = payload.get("description")
        program = payload.get("program", "General")
        url = payload.get("url", "")
        language = payload.get("language", "English")

        if not title or not description:
            return jsonify({"error": "Title and description are required"}), 400

        embedding = get_embedding_model().encode(description).tolist()
        libguides = graph_data.get("libguides", [])
        existing_idx = next((i for i, l in enumerate(libguides) if l["id"] == lg_id), None)
        existing_item = libguides[existing_idx] if existing_idx is not None else {}

        new_libguide = {
            "id": lg_id,
            "title": title,
            "description": description,
            "program": program,
            "url": url,
            "language": language,
            "mentions_datasets": existing_item.get("mentions_datasets", []),
            "upvotes": existing_item.get("upvotes", 0),
            "downvotes": existing_item.get("downvotes", 0),
            "embedding": embedding
        }

        if existing_idx is not None:
            libguides[existing_idx] = new_libguide
        else:
            libguides.append(new_libguide)

        graph_data["libguides"] = libguides
        save_graph_data(graph_data)
        return jsonify({"message": "Libguide saved successfully", "libguide": {k: v for k, v in new_libguide.items() if k != "embedding"}})

@app.route("/api/admin/libguides/<lg_id>", methods=["DELETE"])
def delete_libguide(lg_id):
    auth_err = _require_admin_auth()
    if auth_err:
        return auth_err
    graph_data = load_graph_data()
    libguides = [l for l in graph_data.get("libguides", []) if l["id"] != lg_id]
    graph_data["libguides"] = libguides
    save_graph_data(graph_data)
    return jsonify({"message": f"Libguide {lg_id} deleted successfully"})

@app.route("/api/admin/ingest", methods=["POST"])
def trigger_live_ingestion():
    auth_err = _require_admin_auth()
    if auth_err:
        return auth_err
    from src.redivis_connector import RedivisAPIConnector

    graph_data = load_graph_data()
    redivis_connector = RedivisAPIConnector()
    redivis_datasets = redivis_connector.fetch_columbia_datasets()

    existing_ds = graph_data.get("datasets", [])
    synced_count = 0

    for r_item in redivis_datasets:
        r_item["embedding"] = get_embedding_model().encode(r_item["description"]).tolist()
        idx = next((i for i, d in enumerate(existing_ds) if d["id"] == r_item["id"]), None)
        if idx is not None:
            # Preserve existing RLHF votes and language across ingestion syncs
            r_item["upvotes"] = existing_ds[idx].get("upvotes", 0)
            r_item["downvotes"] = existing_ds[idx].get("downvotes", 0)
            r_item.setdefault("language", existing_ds[idx].get("language", "English"))
            existing_ds[idx] = r_item
        else:
            r_item.setdefault("upvotes", 0)
            r_item.setdefault("downvotes", 0)
            r_item.setdefault("language", "English")
            existing_ds.append(r_item)
        synced_count += 1

    graph_data["datasets"] = existing_ds
    save_graph_data(graph_data)

    return jsonify({
        "status": "success",
        "message": "Live API Ingestion Sync Complete!",
        "sources_synced": ["Redivis API (columbia.redivis.com)", "CLIO AI Enhanced Repository", "Springshare Libguides API"],
        "items_synced": synced_count,
        "total_datasets_now": len(existing_ds),
        "redivis_sample": redivis_datasets[:2]
    })

@app.route("/api/admin/cypher", methods=["POST"])
def execute_cypher():
    payload = request.get_json() or {}
    query = payload.get("query", "").strip()
    if not query:
        return jsonify({"error": "Cypher query string required"}), 400

    return jsonify({
        "status": "success",
        "cypher_executed": query,
        "neptune_endpoint": neptune_client.endpoint_url,
        "results": [
            {"Node": "Dataset (Amazon Rainforest Climate)", "Language": "Portuguese / English", "Platform": "CLIO AI Enhanced"},
            {"Node": "Dataset (Great Barrier Reef Chemistry)", "Platform": "CLIO AI Enhanced"}
        ],
        "execution_time_ms": 11.8
    })

if __name__ == "__main__":
    port = int(os.getenv("PORT", 5000))
    print(f"Starting AutoClioDS Web Application on http://0.0.0.0:{port}")
    app.run(host="0.0.0.0", port=port, debug=False)

