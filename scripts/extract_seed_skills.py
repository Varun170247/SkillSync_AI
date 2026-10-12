from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import time

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from storage.database import (
    get_connection,
    get_or_create_skill,
)
from utils.logger import get_logger

JOBS_FILE = ROOT / "data" / "normalized" / "jobs.jsonl"

SKILL_CATALOG = [
    {"name": "Python", "normalized": "python", "category": "Programming Languages", "pattern": r"\bpython\b"},
    {"name": "SQL", "normalized": "sql", "category": "Programming Languages", "pattern": r"\bsql\b"},
    {"name": "JavaScript", "normalized": "javascript", "category": "Programming Languages", "pattern": r"\bjavascript\b|\bjs\b"},
    {"name": "TypeScript", "normalized": "typescript", "category": "Programming Languages", "pattern": r"\btypescript\b|\bts\b"},
    {"name": "Go", "normalized": "golang", "category": "Programming Languages", "pattern": r"\bgolang\b|\bGo\s+(?:language|code|developer|backend)\b"},
    {"name": "Java", "normalized": "java", "category": "Programming Languages", "pattern": r"\bjava\b(?!\s*script)"},
    {"name": "C++", "normalized": "cpp", "category": "Programming Languages", "pattern": r"\bc\+\+\b"},
    {"name": "C#", "normalized": "csharp", "category": "Programming Languages", "pattern": r"\bc#\b|\bc\s*sharp\b"},
    {"name": "Rust", "normalized": "rust", "category": "Programming Languages", "pattern": r"\brust\b"},
    {"name": "Ruby", "normalized": "ruby", "category": "Programming Languages", "pattern": r"\bruby\b"},
    {"name": "Scala", "normalized": "scala", "category": "Programming Languages", "pattern": r"\bscala\b"},
    {"name": "AWS", "normalized": "aws", "category": "Cloud & Infrastructure", "pattern": r"\baws\b|\bamazon web services\b"},
    {"name": "Azure", "normalized": "azure", "category": "Cloud & Infrastructure", "pattern": r"\bazure\b"},
    {"name": "GCP", "normalized": "gcp", "category": "Cloud & Infrastructure", "pattern": r"\bgcp\b|\bgoogle cloud\b"},
    {"name": "Docker", "normalized": "docker", "category": "Cloud & Infrastructure", "pattern": r"\bdocker\b"},
    {"name": "Kubernetes", "normalized": "kubernetes", "category": "Cloud & Infrastructure", "pattern": r"\bkubernetes\b|\bk8s\b"},
    {"name": "Terraform", "normalized": "terraform", "category": "Cloud & Infrastructure", "pattern": r"\bterraform\b"},
    {"name": "Linux", "normalized": "linux", "category": "Cloud & Infrastructure", "pattern": r"\blinux\b"},
    {"name": "CI/CD", "normalized": "cicd", "category": "Cloud & Infrastructure", "pattern": r"\bci/cd\b|\bcontinuous integration\b"},
    {"name": "Apache Kafka", "normalized": "kafka", "category": "Data Engineering", "pattern": r"\bkafka\b"},
    {"name": "Apache Spark", "normalized": "spark", "category": "Data Engineering", "pattern": r"\bspark\b|\bpyspark\b"},
    {"name": "Apache Airflow", "normalized": "airflow", "category": "Data Engineering", "pattern": r"\bairflow\b"},
    {"name": "Snowflake", "normalized": "snowflake", "category": "Data Engineering", "pattern": r"\bsnowflake\b"},
    {"name": "Databricks", "normalized": "databricks", "category": "Data Engineering", "pattern": r"\bdatabricks\b"},
    {"name": "dbt", "normalized": "dbt", "category": "Data Engineering", "pattern": r"\bdbt\b"},
    {"name": "Pandas", "normalized": "pandas", "category": "Data Engineering", "pattern": r"\bpandas\b"},
    {"name": "PostgreSQL", "normalized": "postgresql", "category": "Databases", "pattern": r"\bpostgres\b|\bpostgresql\b"},
    {"name": "MySQL", "normalized": "mysql", "category": "Databases", "pattern": r"\bmysql\b"},
    {"name": "Redis", "normalized": "redis", "category": "Databases", "pattern": r"\bredis\b"},
    {"name": "MongoDB", "normalized": "mongodb", "category": "Databases", "pattern": r"\bmongodb\b|\bmongo\b"},
    {"name": "OpenSearch", "normalized": "opensearch", "category": "Databases", "pattern": r"\bopensearch\b"},
    {"name": "Elasticsearch", "normalized": "elasticsearch", "category": "Databases", "pattern": r"\belasticsearch\b"},
    {"name": "Machine Learning", "normalized": "machine_learning", "category": "AI & Machine Learning", "pattern": r"\bmachine learning\b|\bml\b"},
    {"name": "Deep Learning", "normalized": "deep_learning", "category": "AI & Machine Learning", "pattern": r"\bdeep learning\b"},
    {"name": "PyTorch", "normalized": "pytorch", "category": "AI & Machine Learning", "pattern": r"\bpytorch\b"},
    {"name": "TensorFlow", "normalized": "tensorflow", "category": "AI & Machine Learning", "pattern": r"\btensorflow\b"},
    {"name": "NLP", "normalized": "nlp", "category": "AI & Machine Learning", "pattern": r"\bnlp\b|\bnatural language processing\b"},
    {"name": "LLM", "normalized": "llm", "category": "AI & Machine Learning", "pattern": r"\bllms?\b|\blarge language models?\b"},
    {"name": "RAG", "normalized": "rag", "category": "AI & Machine Learning", "pattern": r"\brag\b|\bretrieval[- ]augmented generation\b"},
    {"name": "Qdrant", "normalized": "qdrant", "category": "AI & Machine Learning", "pattern": r"\bqdrant\b"},
    {"name": "React", "normalized": "react", "category": "Frontend & Web", "pattern": r"\breact\b(?!\s*native)"},
    {"name": "REST API", "normalized": "rest_api", "category": "API & Backend", "pattern": r"\brest(?:ful)?\s+apis?\b|\brest\b"},
    {"name": "GraphQL", "normalized": "graphql", "category": "API & Backend", "pattern": r"\bgraphql\b"},
    {"name": "Microservices", "normalized": "microservices", "category": "Architecture", "pattern": r"\bmicroservices?\b"},
    {"name": "FastAPI", "normalized": "fastapi", "category": "API & Backend", "pattern": r"\bfastapi\b"},
]

COMPILED_SKILLS = [
    {**entry, "regex": re.compile(entry["pattern"], re.IGNORECASE)}
    for entry in SKILL_CATALOG
]


def extract_skills_from_text(text: str) -> list[dict[str, str]]:
    if not text:
        return []
    try:
        from normalizers.skill_extractor import get_default_extractor
        results = get_default_extractor().extract(text)
        return [{"name": r["name"], "normalized": r["normalized"], "category": r["category"]} for r in results]
    except Exception:
        matches = []
        for skill in COMPILED_SKILLS:
            if skill["regex"].search(text):
                matches.append({
                    "name": skill["name"],
                    "normalized": skill["normalized"],
                    "category": skill["category"],
                })
        return matches


def run_skill_extraction(source_file: Path = JOBS_FILE) -> None:
    logger = get_logger("extract_seed_skills")
    try:
        from normalizers.skill_extractor import get_default_extractor
        extractor = get_default_extractor()
        extractor_ver = extractor.version
    except Exception:
        extractor_ver = "1.0.0"

    logger.info("Starting seed skill extraction (taxonomy version: %s)...", extractor_ver)
    start_time = time.time()

    # Step 1: Pre-seed and cache skills in skills table
    skill_id_cache: dict[str, int] = {}
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT name, skill_id FROM skills;")
            for sname, sid in cur.fetchall():
                skill_id_cache[sname] = sid

            for entry in SKILL_CATALOG:
                sname = entry["name"]
                if sname not in skill_id_cache:
                    sid = get_or_create_skill(cur, sname, entry["normalized"], entry["category"])
                    skill_id_cache[sname] = sid
        conn.commit()
    finally:
        conn.close()

    # Step 2: Read jobs and perform NLP extraction in-memory (lightning fast, zero network traffic)
    logger.info("Reading jobs and performing in-memory NLP skill extraction...")
    all_links: list[tuple[str, int, float]] = []
    jobs_count = 0

    if source_file.exists():
        with source_file.open("r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                r = json.loads(line)
                jobs_count += 1
                job_id = r["job_id"]
                title = r.get("title", "")
                text = r.get("description") or r.get("description_summary") or ""
                detected = extract_skills_from_text(f"{title}\n{text}")
                for item in detected:
                    sid = skill_id_cache.get(item["name"])
                    if sid is not None:
                        all_links.append((job_id, sid, 1.0))
    else:
        conn = get_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT job_id, title, description_summary FROM jobs;")
                for job_id, title, text in cur.fetchall():
                    jobs_count += 1
                    detected = extract_skills_from_text(f"{title}\n{text or ''}")
                    for item in detected:
                        sid = skill_id_cache.get(item["name"])
                        if sid is not None:
                            all_links.append((job_id, sid, 1.0))
        finally:
            conn.close()

    logger.info("NLP extraction completed: detected %s skill links across %s jobs.", len(all_links), jobs_count)

    # Step 3: Insert links into Neon PostgreSQL in resilient batches
    logger.info("Persisting %s skill links into Neon PostgreSQL...", len(all_links))
    batch_size = 2000
    total_inserted = 0

    conn = get_connection()
    try:
        for i in range(0, len(all_links), batch_size):
            batch = all_links[i:i + batch_size]
            placeholders = ",".join(["(%s, %s, %s)"] * len(batch))
            flat_params = []
            for jid, sid, conf in batch:
                flat_params.extend([jid, sid, conf])

            # Retry up to 3 times on transient connection glitches
            for attempt in range(3):
                try:
                    with conn.cursor() as cur:
                        cur.execute(
                            f"""
                            INSERT INTO job_skills (job_id, skill_id, confidence)
                            VALUES {placeholders}
                            ON CONFLICT (job_id, skill_id) DO UPDATE SET
                                confidence = EXCLUDED.confidence;
                            """,
                            flat_params
                        )
                    conn.commit()
                    total_inserted += len(batch)
                    break
                except Exception as exc:
                    if attempt == 2:
                        raise
                    time.sleep(1.0)
                    try:
                        conn.close()
                    except Exception:
                        pass
                    conn = get_connection()

            if (i + len(batch)) % 2500 < batch_size or (i + len(batch)) >= len(all_links):
                logger.info("Persisted %s / %s skill links to database...", total_inserted, len(all_links))

        duration = time.time() - start_time
        logger.info(
            "Extracted and linked %s skill instances across %s jobs in %.2f seconds.",
            total_inserted,
            jobs_count,
            duration
        )

    finally:
        try:
            conn.close()
        except Exception:
            pass


def main() -> None:
    load_dotenv(ROOT / ".env")
    run_skill_extraction()


if __name__ == "__main__":
    main()
