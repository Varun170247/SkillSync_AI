from __future__ import annotations

from pathlib import Path
import sys
import time

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from storage.database import get_connection, init_db, get_db_cursor
from utils.logger import get_logger


def verify_connection() -> bool:
    load_dotenv(ROOT / ".env")
    logger = get_logger("verify_db_connection")

    logger.info("Attempting to connect to PostgreSQL...")
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute("SELECT version();")
            version = cur.fetchone()[0]
            cur.execute("SELECT current_database(), current_user;")
            db_name, db_user = cur.fetchone()
        conn.close()

        print("\n" + "=" * 60)
        print(" [SUCCESS] Cloud PostgreSQL Connection Established Successfully!")
        print("=" * 60)
        print(f" Status:   Connected (PostgreSQL engine active)")
        print(f" Engine:   {version.split(',')[0].strip()}")
        print("=" * 60 + "\n")

    except Exception as exc:
        print("\n" + "!" * 60)
        print(" [ERROR] Failed to connect to PostgreSQL")
        print("!" * 60)
        # Redact any passwords/urls if present in exception
        err_msg = str(exc)
        if "@" in err_msg:
            err_msg = "Connection error (connection string masked for privacy)"
        print(f"Details: {err_msg}\n")
        return False

    logger.info("Initializing database schema if not present...")
    try:
        init_db()
        print(" Database schema initialized successfully (companies, jobs, skills, job_skills).")
    except Exception as exc:
        logger.error("Failed to initialize schema: %s", exc)
        return False

    with get_db_cursor() as cur:
        cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public';")
        tables = [row[0] for row in cur.fetchall()]
        print(f" Tables verified: {', '.join(tables)}")

    return True


if __name__ == "__main__":
    success = verify_connection()
    sys.exit(0 if success else 1)
