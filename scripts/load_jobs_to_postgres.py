from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import time

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from storage.database import (
    get_connection,
    get_or_create_company,
    init_db,
    record_pipeline_run,
)
from utils.logger import get_logger

JOBS_FILE = ROOT / "data" / "normalized" / "jobs.jsonl"


def load_jobs_from_jsonl(file_path: Path = JOBS_FILE, batch_size: int = 1200) -> dict[str, int]:
    logger = get_logger("load_jobs_to_postgres")

    if not file_path.exists():
        logger.error("Normalized jobs file not found: %s. Run normalize_jobs.py first.", file_path)
        return {"inserted": 0, "updated": 0, "skipped": 0, "failed": 0}

    logger.info("Initializing database schema if needed...")
    try:
        init_db()
    except Exception as exc:
        logger.error("Could not connect to or initialize PostgreSQL: %s", exc)
        return {"inserted": 0, "updated": 0, "skipped": 0, "failed": 0}

    company_cache: dict[str, int] = {}
    total_loaded = 0
    inserted_count = 0
    updated_count = 0
    skipped_count = 0
    failed_count = 0
    start_time = time.time()

    logger.info("Starting high-performance batched ingestion from %s (batch size: %s)...", file_path, batch_size)

    conn = get_connection()
    try:
        # Pre-cache existing companies
        with conn.cursor() as cur:
            cur.execute("SELECT name, company_id FROM companies;")
            for name, cid in cur.fetchall():
                company_cache[name] = cid

        current_batch: list[dict] = []

        def flush_batch(records: list[dict]) -> None:
            nonlocal inserted_count, updated_count, skipped_count, failed_count
            if not records:
                return

            with conn.cursor() as cur:
                # Ensure all companies exist
                for rec in records:
                    cname = rec.get("company", "Unknown")
                    if cname not in company_cache:
                        company_cache[cname] = get_or_create_company(cur, cname)

                # Multi-row upsert into jobs
                placeholders = ",".join(["(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"] * len(records))
                flat_params = []
                for r in records:
                    cid = company_cache[r.get("company", "Unknown")]
                    d = r.get("description")
                    d_capped = d[:1200] if d else None
                    flat_params.extend([
                        r["job_id"], cid, r["source_job_id"], r["source"], r["title"], r.get("location"),
                        d_capped, r.get("description_summary"), r.get("employment_type"),
                        r.get("department"), r.get("team"), r.get("job_url"), r.get("apply_url"),
                        r.get("salary_text"), r.get("posted_at"), r.get("updated_at"), r["collected_at"]
                    ])

                sql = f"""
                INSERT INTO jobs (
                    job_id, company_id, source_job_id, source, title, location,
                    description, description_summary, employment_type, department,
                    team, job_url, apply_url, salary_text, posted_at, updated_at, collected_at
                )
                VALUES {placeholders}
                ON CONFLICT (job_id) DO UPDATE SET
                    title = EXCLUDED.title,
                    location = EXCLUDED.location,
                    description = EXCLUDED.description,
                    description_summary = EXCLUDED.description_summary,
                    employment_type = EXCLUDED.employment_type,
                    department = EXCLUDED.department,
                    team = EXCLUDED.team,
                    job_url = EXCLUDED.job_url,
                    apply_url = EXCLUDED.apply_url,
                    salary_text = EXCLUDED.salary_text,
                    updated_at = EXCLUDED.updated_at,
                    collected_at = EXCLUDED.collected_at
                RETURNING job_id, (xmax = 0);
                """
                cur.execute(sql, flat_params)
                upsert_results = cur.fetchall()

                new_job_ids = set()
                for jid, is_new in upsert_results:
                    if is_new:
                        inserted_count += 1
                        new_job_ids.add(jid)
                    else:
                        skipped_count += 1

                # Multi-row snapshots for newly inserted jobs
                new_records = [r for r in records if r["job_id"] in new_job_ids]
                if new_records:
                    snap_placeholders = ",".join(["(%s, %s, %s, %s, 'active', 'initial')"] * len(new_records))
                    snap_params = []
                    for r in new_records:
                        d = r.get("description") or r.get("description_summary") or ""
                        h = hashlib.sha256(d.encode("utf-8")).hexdigest()
                        snap_params.extend([r["job_id"], r["title"], r.get("location"), h])

                    cur.execute(f"""
                    INSERT INTO job_snapshots (job_id, title, location, description_hash, status, change_type)
                    VALUES {snap_placeholders};
                    """, snap_params)

            conn.commit()

        with file_path.open("r", encoding="utf-8") as f:
            for line_no, line in enumerate(f, 1):
                line = line.strip()
                if not line:
                    continue

                try:
                    record = json.loads(line)
                    current_batch.append(record)
                    total_loaded += 1

                    if len(current_batch) >= batch_size:
                        flush_batch(current_batch)
                        current_batch = []
                        logger.info("Ingested %s jobs so far (New: %s, Existing: %s)...", total_loaded, inserted_count, skipped_count)

                except Exception as err:
                    failed_count += 1
                    logger.warning("Failed to process batch at line %s: %s", line_no, err)

            if current_batch:
                flush_batch(current_batch)
                logger.info("Finished batch ingestion: %s total records processed (New: %s, Existing: %s).", total_loaded, inserted_count, skipped_count)

        duration = time.time() - start_time

        with conn.cursor() as cur:
            record_pipeline_run(cur, {
                "stage": "load_postgres",
                "source": "normalized_jsonl",
                "records_fetched": total_loaded,
                "records_normalized": total_loaded,
                "records_inserted": inserted_count,
                "records_updated": updated_count,
                "records_duplicate": skipped_count,
                "records_failed": failed_count,
                "duration_seconds": round(duration, 3),
                "status": "completed" if failed_count == 0 else "partial_success",
                "error_message": None if failed_count == 0 else f"{failed_count} records failed"
            })
            conn.commit()

        logger.info(
            "Ingestion completed: %s total (Inserted: %s, Updated: %s, Skipped/Unchanged: %s, Failed: %s) across %s companies in %.2f seconds.",
            total_loaded,
            inserted_count,
            updated_count,
            skipped_count,
            failed_count,
            len(company_cache),
            duration,
        )

        return {
            "total": total_loaded,
            "inserted": inserted_count,
            "updated": updated_count,
            "skipped": skipped_count,
            "failed": failed_count,
            "duration": round(duration, 2),
        }

    finally:
        conn.close()


def main() -> None:
    load_dotenv(ROOT / ".env")
    load_jobs_from_jsonl()


if __name__ == "__main__":
    main()
