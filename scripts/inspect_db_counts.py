from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from storage.database import get_db_cursor

def inspect_counts():
    with get_db_cursor() as cur:
        for table in ["companies", "jobs", "job_snapshots", "skills", "job_skills", "pipeline_runs"]:
            cur.execute(f"SELECT COUNT(*) FROM {table};")
            count = cur.fetchone()[0]
            print(f"Table '{table}': {count} rows")

if __name__ == "__main__":
    inspect_counts()
