from __future__ import annotations

from pathlib import Path
import sys

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from storage.database import get_db_cursor
from utils.logger import get_logger

ROOT = Path(__file__).resolve().parents[1]


def print_table(title: str, headers: list[str], rows: list[tuple]) -> None:
    print(f"\n{'='*70}")
    print(f" {title.upper()}")
    print(f"{'='*70}")
    if not rows:
        print(" (No data found)")
        return

    # Calculate column widths
    str_rows = [[str(val if val is not None else "") for val in row] for row in rows]
    col_widths = [len(h) for h in headers]
    for row in str_rows:
        for idx, val in enumerate(row):
            col_widths[idx] = max(col_widths[idx], len(val))

    header_fmt = " | ".join(f"{h:<{w}}" for h, w in zip(headers, col_widths))
    sep = "-+-".join("-" * w for w in col_widths)
    print(header_fmt)
    print(sep)
    for row in str_rows:
        print(" | ".join(f"{val:<{w}}" for val, w in zip(row, col_widths)))


def run_analytics() -> None:
    logger = get_logger("query_analytics")
    logger.info("Executing Phase 2 analytical SQL queries...")

    with get_db_cursor() as cursor:
        # Check total counts
        cursor.execute("SELECT COUNT(*) FROM jobs;")
        total_jobs = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM companies;")
        total_companies = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM skills;")
        total_skills = cursor.fetchone()[0]

        print(f"\nDATABASE SUMMARY:")
        print(f"• Total Companies: {total_companies}")
        print(f"• Total Jobs:      {total_jobs}")
        print(f"• Unique Skills:   {total_skills}")

        # 1. Top 15 In-Demand Skills
        cursor.execute(
            """
            SELECT 
                s.name AS skill,
                s.category,
                COUNT(js.job_id) AS jobs,
                ROUND(COUNT(js.job_id) * 100.0 / NULLIF((SELECT COUNT(*) FROM jobs), 0), 1) || '%' AS market_share
            FROM skills s
            JOIN job_skills js ON s.skill_id = js.skill_id
            GROUP BY s.name, s.category
            ORDER BY jobs DESC
            LIMIT 15;
            """
        )
        print_table("Top 15 Most Demanded Skills in Job Postings", ["Skill", "Category", "Job Count", "Share"], cursor.fetchall())

        # 2. Top Companies Hiring
        cursor.execute(
            """
            SELECT c.name, COUNT(j.job_id) AS total_postings
            FROM companies c
            JOIN jobs j ON c.company_id = j.company_id
            GROUP BY c.name
            ORDER BY total_postings DESC
            LIMIT 10;
            """
        )
        print_table("Top 10 Companies by Active Postings", ["Company", "Active Postings"], cursor.fetchall())

        # 3. Top Roles
        cursor.execute(
            """
            SELECT title, COUNT(*) AS count
            FROM jobs
            GROUP BY title
            ORDER BY count DESC
            LIMIT 10;
            """
        )
        print_table("Top 10 Most Common Job Titles", ["Job Title", "Frequency"], cursor.fetchall())

        # 4. Workplace Mode (Remote vs On-Site)
        cursor.execute(
            """
            SELECT 
                CASE 
                    WHEN location ILIKE '%Remote%' THEN 'Remote'
                    WHEN location IS NULL OR location = '' THEN 'Unspecified'
                    ELSE 'On-site / Hybrid'
                END AS workplace,
                COUNT(*) AS count,
                ROUND(COUNT(*) * 100.0 / NULLIF((SELECT COUNT(*) FROM jobs), 0), 1) || '%' AS percentage
            FROM jobs
            GROUP BY workplace
            ORDER BY count DESC;
            """
        )
        print_table("Workplace Type Distribution", ["Workplace Type", "Job Count", "Percentage"], cursor.fetchall())

        # 5. Phase 5: Top Skill Co-occurrence / Combinations
        cursor.execute(
            """
            SELECT 
                s1.name || ' + ' || s2.name AS combination,
                COUNT(*) AS co_occurrences
            FROM job_skills js1
            JOIN job_skills js2 ON js1.job_id = js2.job_id AND js1.skill_id < js2.skill_id
            JOIN skills s1 ON js1.skill_id = s1.skill_id
            JOIN skills s2 ON js2.skill_id = s2.skill_id
            GROUP BY combination
            ORDER BY co_occurrences DESC
            LIMIT 10;
            """
        )
        print_table("Top 10 Skill Combinations (Co-occurrence)", ["Skill Combination", "Job Co-occurrences"], cursor.fetchall())

        # 6. Phase 5: Historical Snapshots & Observation Stability
        cursor.execute(
            """
            SELECT 
                s.name AS skill,
                COUNT(DISTINCT j.job_id) AS current_jobs,
                COUNT(DISTINCT sn.snapshot_id) AS historical_snapshots
            FROM skills s
            JOIN job_skills js ON s.skill_id = js.skill_id
            JOIN jobs j ON js.job_id = j.job_id
            LEFT JOIN job_snapshots sn ON j.job_id = sn.job_id
            GROUP BY s.name
            ORDER BY current_jobs DESC
            LIMIT 10;
            """
        )
        print_table("Skill Demand & Historical Snapshots", ["Skill", "Current Postings", "Snapshot Count"], cursor.fetchall())


def main() -> None:
    load_dotenv(ROOT / ".env")
    run_analytics()


if __name__ == "__main__":
    main()
