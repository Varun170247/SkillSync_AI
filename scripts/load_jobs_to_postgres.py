from __future__ import annotations

import json
from pathlib import Path
import sys
import time

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from storage.database import get_db_cursor, get_or_create_company, init_db, upsert_job
from utils.logger import get_logger

ROOT = Path(__file__).resolve().parents[1]
JOBS_FILE = ROOT / "data" / "normalized" / "jobs.jsonl"


def load_jobs_from_jsonl(file_path: Path = JOBS_FILE, batch_size: int = 500) -> None:
    logger = get_logger("load_jobs_to_postgres")

    if not file_path.exists():
        logger.error("Normalized jobs file not found: %s. Run normalize_jobs.py first.", file_path)
        return

    logger.info("Initializing database schema if needed...")
    try:
        init_db()
    except Exception as exc:
        logger.error("Could not connect to or initialize PostgreSQL: %s", exc)
        logger.info("Please verify PostgreSQL is running (e.g. docker compose up -d) and credentials in .env are correct.")
        return

    company_cache: dict[str, int] = {}
    total_loaded = 0
    start_time = time.time()

    logger.info("Starting ingestion from %s...", file_path)

    with file_path.open("r", encoding="utf-8") as f:
        with get_db_cursor() as cursor:
            batch_count = 0
            for line_no, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue

                try:
                    record = json.loads(line)
                    company_name = record.get("company", "Unknown")

                    if company_name not in company_cache:
                        company_cache[company_name] = get_or_create_company(cursor, company_name)

                    company_id = company_cache[company_name]
                    upsert_job(cursor, record, company_id)
                    total_loaded += 1
                    batch_count += 1

                    if batch_count >= batch_size:
                        logger.info("Ingested %s jobs so far...", total_loaded)
                        batch_count = 0

                except Exception as err:
                    logger.warning("Failed to ingest record at line %s: %s", line_no, err)

    duration = time.time() - start_time
    logger.info(
        "Successfully ingested %s jobs across %s companies in %.2f seconds.",
        total_loaded,
        len(company_cache),
        duration,
    )


def main() -> None:
    load_dotenv(ROOT / ".env")
    load_jobs_from_jsonl()


if __name__ == "__main__":
    main()
