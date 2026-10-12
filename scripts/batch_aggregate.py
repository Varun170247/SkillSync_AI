from __future__ import annotations

import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from utils.logger import get_logger

JOBS_FILE = ROOT / "data" / "normalized" / "jobs.jsonl"
OUTPUT_DIR = ROOT / "data" / "batch_analytics"


def run_batch_aggregation(input_path: Path = JOBS_FILE, output_dir: Path = OUTPUT_DIR) -> dict[str, int]:
    logger = get_logger("batch_aggregate")
    logger.info("Starting batch aggregation and cleaning job...")
    start_time = time.time()

    if not input_path.exists():
        logger.error("Input file %s not found.", input_path)
        return {}

    output_dir.mkdir(parents=True, exist_ok=True)

    company_counts: dict[str, int] = {}
    source_counts: dict[str, int] = {}
    location_counts: dict[str, int] = {}
    total_records = 0
    unique_ids: set[str] = set()

    with input_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            total_records += 1
            record = json.loads(line)
            job_id = record.get("job_id")
            if job_id in unique_ids:
                continue
            unique_ids.add(job_id)

            comp = record.get("company", "Unknown")
            company_counts[comp] = company_counts.get(comp, 0) + 1

            src = record.get("source", "unknown")
            source_counts[src] = source_counts.get(src, 0) + 1

            loc = record.get("location") or "Unspecified"
            location_counts[loc] = location_counts.get(loc, 0) + 1

    duration = time.time() - start_time
    summary = {
        "total_records_processed": total_records,
        "unique_jobs": len(unique_ids),
        "unique_companies": len(company_counts),
        "duration_seconds": round(duration, 3),
    }

    # Write aggregated summary
    summary_file = output_dir / "summary.json"
    summary_file.write_text(json.dumps({
        "metrics": summary,
        "top_companies": sorted(company_counts.items(), key=lambda x: x[1], reverse=True)[:10],
        "sources": source_counts,
    }, indent=2), encoding="utf-8")

    logger.info("Batch aggregation completed: %s unique jobs across %s companies in %.3fs",
                len(unique_ids), len(company_counts), duration)
    return summary


def main() -> None:
    run_batch_aggregation()


if __name__ == "__main__":
    main()
