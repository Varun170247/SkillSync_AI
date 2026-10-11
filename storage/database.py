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


def load_db_config() -> dict[str, Any]:
    load_dotenv(ROOT / ".env")
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        return {"conninfo": database_url}

    return {
        "host": os.getenv("DB_HOST", "localhost"),
        "port": int(os.getenv("DB_PORT", "5432")),
        "dbname": os.getenv("DB_NAME", "postgres"),
        "user": os.getenv("DB_USER", "postgres"),
        "password": os.getenv("DB_PASSWORD", "postgres"),
    }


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


def upsert_job(cursor: psycopg.Cursor, job_data: dict[str, Any], company_id: int) -> None:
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
        )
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
            collected_at = EXCLUDED.collected_at;
        """,
        {**job_data, "company_id": company_id}
    )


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
