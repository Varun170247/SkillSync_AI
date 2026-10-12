from __future__ import annotations

import os
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Generator

try:
    import psycopg
except ImportError:
    try:
        import psycopg2 as psycopg
    except ImportError:
        psycopg = None
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCHEMA_PATH = ROOT / "sql" / "schema.sql"

load_dotenv(ROOT / ".env")


def load_db_config() -> dict[str, Any]:
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        return {"conninfo": database_url}

    config: dict[str, Any] = {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "5432")),
        "dbname": os.getenv("DB_NAME", "postgres"),
        "user": os.getenv("DB_USER", "postgres"),
        "password": os.getenv("DB_PASSWORD", "postgres"),
    }
    sslmode = os.getenv("DB_SSLMODE")
    if sslmode:
        config["sslmode"] = sslmode
    return config


def get_connection():
    if psycopg is None:
        raise ImportError(
            "Neither 'psycopg' nor 'psycopg2' is installed. "
            "Please install it using: pip install psycopg[binary] or pip install psycopg2-binary"
        )
    config = load_db_config()
    if "conninfo" in config:
        return psycopg.connect(config["conninfo"])
    return psycopg.connect(**config)


@contextmanager
def get_db_cursor() -> Generator[psycopg.Cursor, None, None]:
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            yield cursor
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(schema_path: Path = DEFAULT_SCHEMA_PATH) -> None:
    schema_sql = schema_path.read_text(encoding="utf-8")
    with get_db_cursor() as cursor:
        cursor.execute(schema_sql)


def get_or_create_company(cursor: psycopg.Cursor, name: str) -> int:
    cursor.execute(
        """
        INSERT INTO companies (name)
        VALUES (%s)
        ON CONFLICT (name) DO UPDATE SET name = EXCLUDED.name
        RETURNING company_id;
        """,
        (name,)
    )
    row = cursor.fetchone()
    if not row:
        raise RuntimeError(f"Failed to upsert company: {name}")
    return int(row[0])


def upsert_job_with_snapshot(
    cursor: psycopg.Cursor,
    job_data: dict[str, Any],
    company_id: int,
    track_snapshot: bool = True
) -> str:
    import hashlib
    job_id = job_data["job_id"]
    desc = job_data.get("description") or job_data.get("description_summary") or ""
    desc_hash = hashlib.sha256(desc.encode("utf-8")).hexdigest()
    title = job_data.get("title", "")
    location = job_data.get("location")

    cursor.execute("SELECT title, location, description FROM jobs WHERE job_id = %s;", (job_id,))
    existing = cursor.fetchone()

    if existing is None:
        cursor.execute(
            """
            INSERT INTO jobs (
                job_id, company_id, source_job_id, source, title, location,
                description, description_summary, employment_type, department,
                team, job_url, apply_url, salary_text, posted_at, updated_at, collected_at
            )
            VALUES (
                %(job_id)s, %(company_id)s, %(source_job_id)s, %(source)s, %(title)s, %(location)s,
                %(description)s, %(description_summary)s, %(employment_type)s, %(department)s,
                %(team)s, %(job_url)s, %(apply_url)s, %(salary_text)s, %(posted_at)s, %(updated_at)s, %(collected_at)s
            );
            """,
            {**job_data, "company_id": company_id}
        )
        if track_snapshot:
            cursor.execute(
                """
                INSERT INTO job_snapshots (job_id, title, location, description_hash, status, change_type)
                VALUES (%s, %s, %s, %s, 'active', 'initial');
                """,
                (job_id, title, location, desc_hash)
            )
        return "inserted"

    old_title, old_location, old_desc = existing
    has_changed = (old_title != title) or (old_location != location) or (old_desc != job_data.get("description"))

    if has_changed:
        change_type = "updated_content" if (old_desc != job_data.get("description")) else "updated_metadata"
        cursor.execute(
            """
            UPDATE jobs SET
                title = %(title)s,
                location = %(location)s,
                description = %(description)s,
                description_summary = %(description_summary)s,
                employment_type = %(employment_type)s,
                department = %(department)s,
                team = %(team)s,
                job_url = %(job_url)s,
                apply_url = %(apply_url)s,
                salary_text = %(salary_text)s,
                updated_at = %(updated_at)s,
                collected_at = %(collected_at)s
            WHERE job_id = %(job_id)s;
            """,
            job_data
        )
        if track_snapshot:
            cursor.execute(
                """
                INSERT INTO job_snapshots (job_id, title, location, description_hash, status, change_type)
                VALUES (%s, %s, %s, %s, 'active', %s);
                """,
                (job_id, title, location, desc_hash, change_type)
            )
        return "updated"

    # Unchanged observation: update collected_at without bloating snapshots
    cursor.execute("UPDATE jobs SET collected_at = %(collected_at)s WHERE job_id = %(job_id)s;", job_data)
    return "unchanged"


def upsert_job(cursor: psycopg.Cursor, job_data: dict[str, Any], company_id: int) -> None:
    upsert_job_with_snapshot(cursor, job_data, company_id, track_snapshot=True)


def record_pipeline_run(cursor: psycopg.Cursor, metrics: dict[str, Any]) -> int:
    cursor.execute(
        """
        INSERT INTO pipeline_runs (
            stage, source, records_fetched, records_normalized,
            records_inserted, records_updated, records_duplicate,
            records_failed, duration_seconds, status, error_message
        )
        VALUES (
            %(stage)s, %(source)s, %(records_fetched)s, %(records_normalized)s,
            %(records_inserted)s, %(records_updated)s, %(records_duplicate)s,
            %(records_failed)s, %(duration_seconds)s, %(status)s, %(error_message)s
        )
        RETURNING run_id;
        """,
        metrics
    )
    row = cursor.fetchone()
    return int(row[0]) if row else -1


def get_or_create_skill(cursor: psycopg.Cursor, name: str, normalized_name: str, category: str | None = None) -> int:
    cursor.execute(
        """
        INSERT INTO skills (name, normalized_name, category)
        VALUES (%s, %s, %s)
        ON CONFLICT (name) DO UPDATE SET
            normalized_name = EXCLUDED.normalized_name,
            category = COALESCE(EXCLUDED.category, skills.category)
        RETURNING skill_id;
        """,
        (name, normalized_name, category)
    )
    row = cursor.fetchone()
    if not row:
        raise RuntimeError(f"Failed to upsert skill: {name}")
    return int(row[0])


def link_job_skill(cursor: psycopg.Cursor, job_id: str, skill_id: int, confidence: float = 1.0) -> None:
    cursor.execute(
        """
        INSERT INTO job_skills (job_id, skill_id, confidence)
        VALUES (%s, %s, %s)
        ON CONFLICT (job_id, skill_id) DO UPDATE SET
            confidence = EXCLUDED.confidence;
        """,
        (job_id, skill_id, confidence)
    )
