from __future__ import annotations

import re
from pathlib import Path
import sys
import time

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from storage.database import get_db_cursor, get_or_create_skill, link_job_skill
from utils.logger import get_logger

ROOT = Path(__file__).resolve().parents[1]

# Curated seed skill catalog for software engineering and data roles
SKILL_CATALOG = [
    # Languages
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

    # Cloud & DevOps
    {"name": "AWS", "normalized": "aws", "category": "Cloud & Infrastructure", "pattern": r"\baws\b|\bamazon web services\b"},
    {"name": "Azure", "normalized": "azure", "category": "Cloud & Infrastructure", "pattern": r"\bazure\b"},
    {"name": "GCP", "normalized": "gcp", "category": "Cloud & Infrastructure", "pattern": r"\bgcp\b|\bgoogle cloud\b"},
    {"name": "Docker", "normalized": "docker", "category": "Cloud & Infrastructure", "pattern": r"\bdocker\b"},
    {"name": "Kubernetes", "normalized": "kubernetes", "category": "Cloud & Infrastructure", "pattern": r"\bkubernetes\b|\bk8s\b"},
    {"name": "Terraform", "normalized": "terraform", "category": "Cloud & Infrastructure", "pattern": r"\bterraform\b"},
    {"name": "Linux", "normalized": "linux", "category": "Cloud & Infrastructure", "pattern": r"\blinux\b"},
    {"name": "CI/CD", "normalized": "cicd", "category": "Cloud & Infrastructure", "pattern": r"\bci/cd\b|\bcontinuous integration\b"},

    # Big Data & Streaming
    {"name": "Apache Kafka", "normalized": "kafka", "category": "Data Engineering", "pattern": r"\bkafka\b"},
    {"name": "Apache Spark", "normalized": "spark", "category": "Data Engineering", "pattern": r"\bspark\b|\bpyspark\b"},
    {"name": "Apache Airflow", "normalized": "airflow", "category": "Data Engineering", "pattern": r"\bairflow\b"},
    {"name": "Snowflake", "normalized": "snowflake", "category": "Data Engineering", "pattern": r"\bsnowflake\b"},
    {"name": "Databricks", "normalized": "databricks", "category": "Data Engineering", "pattern": r"\bdatabricks\b"},
    {"name": "dbt", "normalized": "dbt", "category": "Data Engineering", "pattern": r"\bdbt\b"},
    {"name": "Pandas", "normalized": "pandas", "category": "Data Engineering", "pattern": r"\bpandas\b"},

    # Databases & Storage
    {"name": "PostgreSQL", "normalized": "postgresql", "category": "Databases", "pattern": r"\bpostgres\b|\bpostgresql\b"},
    {"name": "MySQL", "normalized": "mysql", "category": "Databases", "pattern": r"\bmysql\b"},
    {"name": "Redis", "normalized": "redis", "category": "Databases", "pattern": r"\bredis\b"},
    {"name": "MongoDB", "normalized": "mongodb", "category": "Databases", "pattern": r"\bmongodb\b|\bmongo\b"},
    {"name": "OpenSearch", "normalized": "opensearch", "category": "Databases", "pattern": r"\bopensearch\b"},
    {"name": "Elasticsearch", "normalized": "elasticsearch", "category": "Databases", "pattern": r"\belasticsearch\b"},

    # AI, ML & RAG
    {"name": "Machine Learning", "normalized": "machine_learning", "category": "AI & Machine Learning", "pattern": r"\bmachine learning\b|\bml\b"},
    {"name": "Deep Learning", "normalized": "deep_learning", "category": "AI & Machine Learning", "pattern": r"\bdeep learning\b"},
    {"name": "PyTorch", "normalized": "pytorch", "category": "AI & Machine Learning", "pattern": r"\bpytorch\b"},
    {"name": "TensorFlow", "normalized": "tensorflow", "category": "AI & Machine Learning", "pattern": r"\btensorflow\b"},
    {"name": "NLP", "normalized": "nlp", "category": "AI & Machine Learning", "pattern": r"\bnlp\b|\bnatural language processing\b"},
    {"name": "LLM", "normalized": "llm", "category": "AI & Machine Learning", "pattern": r"\bllms?\b|\blarge language models?\b"},
    {"name": "RAG", "normalized": "rag", "category": "AI & Machine Learning", "pattern": r"\brag\b|\bretrieval[- ]augmented generation\b"},
    {"name": "Qdrant", "normalized": "qdrant", "category": "AI & Machine Learning", "pattern": r"\bqdrant\b"},

    # Web & Architecture
    {"name": "React", "normalized": "react", "category": "Frontend & Web", "pattern": r"\breact\b(?!\s*native)"},
    {"name": "REST API", "normalized": "rest_api", "category": "API & Backend", "pattern": r"\brest(?:ful)?\s+apis?\b|\brest\b"},
    {"name": "GraphQL", "normalized": "graphql", "category": "API & Backend", "pattern": r"\bgraphql\b"},
    {"name": "Microservices", "normalized": "microservices", "category": "Architecture", "pattern": r"\bmicroservices?\b"},
    {"name": "FastAPI", "normalized": "fastapi", "category": "API & Backend", "pattern": r"\bfastapi\b"},
]

COMPILED_SKILLS = [
    {
        **entry,
        "regex": re.compile(entry["pattern"], re.IGNORECASE)
    }
    for entry in SKILL_CATALOG
]


def extract_skills_from_text(text: str) -> list[dict[str, str]]:
    if not text:
        return []
    matches = []
    for skill in COMPILED_SKILLS:
        if skill["regex"].search(text):
            matches.append({
                "name": skill["name"],
                "normalized": skill["normalized"],
                "category": skill["category"],
            })
    return matches


def run_skill_extraction() -> None:
    logger = get_logger("extract_seed_skills")
    logger.info("Starting seed skill extraction for jobs stored in PostgreSQL...")
    start_time = time.time()

    skill_id_cache: dict[str, int] = {}
    total_links = 0
    jobs_processed = 0

    with get_db_cursor() as cursor:
        cursor.execute("SELECT job_id, title, COALESCE(description, description_summary) FROM jobs;")
        rows = cursor.fetchall()
        jobs_processed = len(rows)

        if not jobs_processed:
            logger.warning("No jobs found in database. Run scripts/load_jobs_to_postgres.py first.")
            return

        logger.info("Found %s jobs to analyze for skills...", jobs_processed)

        for job_id, title, text in rows:
            full_content = f"{title}\n{text or ''}"
            detected_skills = extract_skills_from_text(full_content)

            for item in detected_skills:
                skill_name = item["name"]
                if skill_name not in skill_id_cache:
                    skill_id = get_or_create_skill(cursor, skill_name, item["normalized"], item["category"])
                    skill_id_cache[skill_name] = skill_id
                else:
                    skill_id = skill_id_cache[skill_name]

                link_job_skill(cursor, job_id, skill_id, confidence=1.0)
                total_links += 1

    duration = time.time() - start_time
    logger.info(
        "Extracted and linked %s skill instances across %s jobs (identified %s unique skills) in %.2f seconds.",
        total_links,
        jobs_processed,
        len(skill_id_cache),
        duration
    )


def main() -> None:
    load_dotenv(ROOT / ".env")
    run_skill_extraction()


if __name__ == "__main__":
    main()
