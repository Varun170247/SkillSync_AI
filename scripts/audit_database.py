from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from storage.database import get_connection


def run_audit() -> None:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            # 1. Verification of job counts and uniqueness
            cur.execute("""
                SELECT 
                    COUNT(*) AS total_jobs,
                    COUNT(DISTINCT job_id) AS unique_job_ids,
                    COUNT(*) - COUNT(DISTINCT job_id) AS duplicates
                FROM jobs;
            """)
            total_jobs, unique_jobs, duplicates = cur.fetchone()

            # Job skills count and uniqueness
            cur.execute("""
                SELECT 
                    COUNT(*) AS total_links,
                    COUNT(DISTINCT (job_id, skill_id)) AS unique_links,
                    COUNT(DISTINCT job_id) AS jobs_with_skills,
                    COUNT(DISTINCT skill_id) AS distinct_skills_linked
                FROM job_skills;
            """)
            total_links, unique_links, jobs_with_skills, distinct_skills_linked = cur.fetchone()

            # Other tables
            cur.execute("SELECT COUNT(*) FROM companies;")
            total_companies = cur.fetchone()[0]

            cur.execute("SELECT COUNT(*) FROM job_snapshots;")
            total_snapshots = cur.fetchone()[0]

            cur.execute("SELECT COUNT(*) FROM skills;")
            total_skills = cur.fetchone()[0]

            cur.execute("SELECT COUNT(*) FROM pipeline_runs;")
            total_runs = cur.fetchone()[0]

            print("\n" + "=" * 65)
            print(" 1. DATABASE RECORD & INTEGRITY AUDIT")
            print("=" * 65)
            print(f" Total Jobs in `jobs`:             {total_jobs:,}")
            print(f" Distinct `job_id` PKs:            {unique_jobs:,}")
            print(f" Duplicate `job_id` Count:         {duplicates}")
            print(f" Companies Registered:             {total_companies}")
            print(f" Historical Snapshots Recorded:    {total_snapshots:,}")
            print(f" Total Job-Skill Links:            {total_links:,}")
            print(f" Distinct (job_id, skill_id) Links:{unique_links:,}")
            print(f" Jobs with >= 1 Skill:            {jobs_with_skills:,} ({jobs_with_skills*100.0/max(1, total_jobs):.1f}%)")
            print(f" Skills Master Catalog:            {total_skills} (Linked: {distinct_skills_linked})")
            print(f" Recorded Pipeline Runs:           {total_runs}")

            # 2. Measurement of actual table and index sizes
            cur.execute("""
                SELECT 
                    relname AS table_name,
                    pg_total_relation_size(c.oid) AS total_bytes,
                    pg_relation_size(c.oid) AS table_bytes,
                    pg_indexes_size(c.oid) AS index_bytes,
                    pg_size_pretty(pg_total_relation_size(c.oid)) AS total_size_pretty,
                    pg_size_pretty(pg_relation_size(c.oid)) AS table_size_pretty,
                    pg_size_pretty(pg_indexes_size(c.oid)) AS index_size_pretty
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public' 
                  AND c.relkind = 'r'
                  AND relname IN ('jobs', 'job_snapshots', 'job_skills', 'companies', 'skills', 'pipeline_runs')
                ORDER BY pg_total_relation_size(c.oid) DESC;
            """)
            table_sizes = cur.fetchall()

            print("\n" + "=" * 65)
            print(" 2. POSTGRESQL STORAGE & INDEX MEASUREMENTS")
            print("=" * 65)
            print(f"{'Table':<15} | {'Table Size':<12} | {'Index Size':<12} | {'Total Size':<12}")
            print("-" * 65)
            total_db_bytes = 0
            for name, tot_b, tbl_b, idx_b, tot_p, tbl_p, idx_p in table_sizes:
                total_db_bytes += tot_b
                print(f"{name:<15} | {tbl_p:<12} | {idx_p:<12} | {tot_p:<12}")

            cur.execute("SELECT pg_size_pretty(%s::bigint);", (total_db_bytes,))
            pretty_total = cur.fetchone()[0]
            print("-" * 65)
            print(f"TOTAL SCHEMA USAGE: {pretty_total} ({total_db_bytes:,} bytes)")

            # 3. Storage extrapolation for 100,000 jobs
            if total_jobs > 0:
                bytes_per_job = total_db_bytes / total_jobs
                est_100k_bytes = bytes_per_job * 100_000
                cur.execute("SELECT pg_size_pretty(%s::bigint);", (int(est_100k_bytes),))
                est_100k_pretty = cur.fetchone()[0]

                print("\n" + "=" * 65)
                print(" 3. STORAGE ESTIMATE FOR 100,000 REAL JOBS")
                print("=" * 65)
                print(f" Measured Overhead per Job:        {bytes_per_job:,.2f} bytes (~{bytes_per_job/1024:.2f} KB/job)")
                print(f" Estimated Database Size (100k):   {est_100k_pretty} ({int(est_100k_bytes):,} bytes)")
                print(f" Neon Free Tier (0.5 GB / 500 MB): {'Within Free Tier' if est_100k_bytes < 500*1024*1024 else 'Exceeds Free Tier'}")
                print("=" * 65 + "\n")

    finally:
        conn.close()


if __name__ == "__main__":
    run_audit()
