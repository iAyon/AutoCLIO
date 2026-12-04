import csv
import json
import os
import re


def slugify_id(prefix: str, value: str) -> str:
    """Builds a deterministic node ID slug from a label string."""
    cleaned = re.sub(r"[^a-z0-9]+", "_", str(value).lower()).strip("_")
    return f"{prefix}_{cleaned}"


def cypher_escape(value: str) -> str:
    """Escapes backslashes and single quotes for safe single-quoted Cypher literals."""
    return str(value or "").replace("\\", "\\\\").replace("'", "\\'")


def export_opencypher(data_path: str = "data/mock_graph_nodes.json", out_dir: str = "data/opencypher"):
    print("Exporting mock graph data to AWS Neptune OpenCypher format...")

    with open(data_path, "r", encoding="utf-8") as f:
        graph_data = json.load(f)

    os.makedirs(out_dir, exist_ok=True)
    datasets = graph_data.get("datasets", [])
    libguides = graph_data.get("libguides", [])
    dataset_ids = {ds["id"] for ds in datasets}

    # 1. Export Dataset Nodes
    dataset_csv = os.path.join(out_dir, "datasets.csv")
    with open(dataset_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id:ID", "title:string", "description:string", "platform:string", "access_level:string", "manager:string", ":LABEL"])
        for ds in datasets:
            writer.writerow([
                ds["id"],
                ds.get("title", ""),
                ds.get("description", ""),
                ds.get("platform", ""),
                ds.get("access_level", ""),
                ds.get("manager", ""),
                "Dataset",
            ])
    print(f"Wrote {dataset_csv}")

    # 2. Export Libguide Nodes
    libguide_csv = os.path.join(out_dir, "libguides.csv")
    with open(libguide_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id:ID", "title:string", "description:string", "program:string", ":LABEL"])
        for lg in libguides:
            writer.writerow([
                lg["id"],
                lg.get("title", ""),
                lg.get("description", ""),
                lg.get("program", ""),
                "Libguide",
            ])
    print(f"Wrote {libguide_csv}")

    # 3. Collect Platform, SubjectSpecialist, and AcademicProgram Nodes deterministically
    platforms = sorted({ds["platform"] for ds in datasets if ds.get("platform")})
    specialists = {}
    for ds in datasets:
        mgr = ds.get("manager")
        if mgr and mgr not in specialists:
            specialists[mgr] = f"spec_{mgr.lower()}"
    programs = sorted({lg["program"] for lg in libguides if lg.get("program")})

    platform_csv = os.path.join(out_dir, "platforms.csv")
    with open(platform_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id:ID", "name:string", ":LABEL"])
        for p in platforms:
            writer.writerow([f"platform_{p.lower().replace(' ', '_')}", p, "Platform"])
    print(f"Wrote {platform_csv}")

    specialist_csv = os.path.join(out_dir, "specialists.csv")
    with open(specialist_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id:ID", "name:string", ":LABEL"])
        for name in sorted(specialists):
            writer.writerow([specialists[name], name, "SubjectSpecialist"])
    print(f"Wrote {specialist_csv}")

    program_csv = os.path.join(out_dir, "programs.csv")
    with open(program_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id:ID", "name:string", ":LABEL"])
        for prog in programs:
            writer.writerow([slugify_id("prog", prog), prog, "AcademicProgram"])
    print(f"Wrote {program_csv}")

    # 4. Export Relationships (HOSTED_ON, MANAGED_BY, TARGETS_PROGRAM, MENTIONS)
    edges = []
    for ds in datasets:
        if ds.get("platform"):
            edges.append((ds["id"], f"platform_{ds['platform'].lower().replace(' ', '_')}", "HOSTED_ON"))
        if ds.get("manager"):
            edges.append((ds["id"], specialists[ds["manager"]], "MANAGED_BY"))

    for lg in libguides:
        if lg.get("program"):
            edges.append((lg["id"], slugify_id("prog", lg["program"]), "TARGETS_PROGRAM"))
        for ds_id in lg.get("mentions_datasets", []):
            if ds_id in dataset_ids:
                edges.append((lg["id"], ds_id, "MENTIONS"))

    edges_csv = os.path.join(out_dir, "edges.csv")
    with open(edges_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([":START_ID", ":END_ID", ":TYPE"])
        for start_id, end_id, rel_type in edges:
            writer.writerow([start_id, end_id, rel_type])
    print(f"Wrote {edges_csv}")

    # 5. Export Standalone Escaped Cypher Seed File
    cypher_seed = os.path.join(out_dir, "seed_graph.cypher")
    with open(cypher_seed, "w", encoding="utf-8") as f:
        f.write("// Columbia Library Knowledge Graph Seed Queries (OpenCypher / Neo4j / AWS Neptune)\n\n")

        for ds in datasets:
            f.write(
                f"CREATE (d:Dataset {{id: '{cypher_escape(ds['id'])}', title: '{cypher_escape(ds['title'])}', "
                f"platform: '{cypher_escape(ds.get('platform', ''))}', access_level: '{cypher_escape(ds.get('access_level', ''))}'}});\n"
            )

        for lg in libguides:
            f.write(
                f"CREATE (l:Libguide {{id: '{cypher_escape(lg['id'])}', title: '{cypher_escape(lg['title'])}', "
                f"program: '{cypher_escape(lg.get('program', ''))}'}});\n"
            )

        for p in platforms:
            p_id = f"platform_{p.lower().replace(' ', '_')}"
            f.write(f"CREATE (p:Platform {{id: '{cypher_escape(p_id)}', name: '{cypher_escape(p)}'}});\n")

        for name in sorted(specialists):
            f.write(f"CREATE (s:SubjectSpecialist {{id: '{cypher_escape(specialists[name])}', name: '{cypher_escape(name)}'}});\n")

        for prog in programs:
            f.write(f"CREATE (prg:AcademicProgram {{id: '{cypher_escape(slugify_id('prog', prog))}', name: '{cypher_escape(prog)}'}});\n")

        label_map = {
            "HOSTED_ON": ("Dataset", "Platform"),
            "MANAGED_BY": ("Dataset", "SubjectSpecialist"),
            "TARGETS_PROGRAM": ("Libguide", "AcademicProgram"),
            "MENTIONS": ("Libguide", "Dataset"),
        }
        for start_id, end_id, rel_type in edges:
            src_lbl, dst_lbl = label_map[rel_type]
            f.write(
                f"MATCH (a:{src_lbl} {{id: '{cypher_escape(start_id)}'}}), "
                f"(b:{dst_lbl} {{id: '{cypher_escape(end_id)}'}}) "
                f"CREATE (a)-[:{rel_type}]->(b);\n"
            )

    print(f"Wrote {cypher_seed}")
    print("OpenCypher export complete!")


if __name__ == "__main__":
    export_opencypher()
