from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
import re
import sys
import time
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from utils.logger import get_logger

import gzip

RAW_MUSE_DIR = ROOT / "data" / "raw" / "muse"
CHECKPOINT_FILE = ROOT / "data" / "checkpoints" / "muse_checkpoint.json"
MUSE_BASE_URL = "https://www.themuse.com/api/public/jobs"

BULK_CATEGORIES = [
    "Consulting",
    "Insurance",
    "Manufacturing and Warehouse",
    "Real Estate",
    "Social Services",
    "Transportation and Logistics",
    "Food and Hospitality",
    "Government",
    "Fundraising and Development",
    "Entertainment and Travel",
    "Art, Fashion, and Design",
    "Sports and Recreation",
    "Public Relations",
    "Administration",
]


def load_muse_checkpoint() -> dict:
    if CHECKPOINT_FILE.exists():
        try:
            return json.loads(CHECKPOINT_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {"completed_keys": [], "total_jobs": 0}
    return {"completed_keys": [], "total_jobs": 0}


def save_muse_checkpoint(ckpt: dict) -> None:
    CHECKPOINT_FILE.parent.mkdir(parents=True, exist_ok=True)
    CHECKPOINT_FILE.write_text(json.dumps(ckpt, indent=2), encoding="utf-8")


def _safe_name(text: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_").lower()


def fetch_muse_category_page(category: str, page: int) -> int:
    slug = f"cat_{_safe_name(category)}_p{page}"
    gz_path = RAW_MUSE_DIR / f"{slug}.json.gz"
    json_path = RAW_MUSE_DIR / f"{slug}.json"
    if gz_path.exists() or json_path.exists():
        return 0

    url = f"{MUSE_BASE_URL}?category={urllib.parse.quote_plus(category)}&page={page}"
    req = urllib.request.Request(url, headers={"User-Agent": "SkillSync-BulkCollector/1.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    jobs = data.get("results", [])
                    if not jobs:
                        return 0
                    payload = {
                        "source": "muse",
                        "company": "TheMuse",
                        "source_identifier": slug,
                        "collected_at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "response": data,
                    }
                    gz_path.write_bytes(gzip.compress(json.dumps(payload).encode("utf-8")))
                    return len(jobs)
        except urllib.error.HTTPError as err:
            if err.code == 400:
                return -1
            time.sleep(0.4 * (attempt + 1))
        except Exception:
            time.sleep(0.4 * (attempt + 1))
    return 0


def fetch_muse_segment_page(category: str, level: str, page: int) -> int:
    slug = f"{_safe_name(category)}_{_safe_name(level)}_p{page}"
    gz_path = RAW_MUSE_DIR / f"{slug}.json.gz"
    json_path = RAW_MUSE_DIR / f"{slug}.json"
    if gz_path.exists() or json_path.exists():
        return 0

    url = (
        f"{MUSE_BASE_URL}?category={urllib.parse.quote_plus(category)}"
        f"&level={urllib.parse.quote_plus(level)}&page={page}"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "SkillSync-BulkCollector/1.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    jobs = data.get("results", [])
                    if not jobs:
                        return 0
                    payload = {
                        "source": "muse",
                        "company": "TheMuse",
                        "source_identifier": slug,
                        "collected_at": time.strftime("%Y-%m-%dT%H:%M:%SZ"),
                        "response": data,
                    }
                    gz_path.write_bytes(gzip.compress(json.dumps(payload).encode("utf-8")))
                    return len(jobs)
        except urllib.error.HTTPError as err:
            if err.code == 400:
                return -1
            time.sleep(0.4 * (attempt + 1))
        except Exception:
            time.sleep(0.4 * (attempt + 1))
    return 0


def run_bulk_collection(
    target_jobs: int = 90000,
    max_pages_per_segment: int = 60,
    max_workers: int = 16,
) -> dict[str, int]:
    logger = get_logger("bulk_collect_muse")
    RAW_MUSE_DIR.mkdir(parents=True, exist_ok=True)
    ckpt = load_muse_checkpoint()

    logger.info("Starting high-throughput category collection targeting %s total jobs...", target_jobs)
    t0 = time.time()
    total_fetched = ckpt.get("total_jobs", 0)
    pages_done = 0

    # Build queue of category pages
    futures_dict = {}
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        for cat in BULK_CATEGORIES:
            for page in range(1, 35):
                f = pool.submit(fetch_muse_category_page, cat, page)
                futures_dict[f] = f"cat:{cat}:{page}"

        logger.info("Submitted %s parallel tasks across 16 high-volume job categories.", len(futures_dict))

        for future in as_completed(futures_dict):
            tag = futures_dict[future]
            try:
                res = future.result()
                if res > 0:
                    total_fetched += res
                    pages_done += 1
                if pages_done % 100 == 0 and pages_done > 0:
                    logger.info("Progress: %s pages collected (%s jobs accumulated so far)...",
                                pages_done, total_fetched)
                    ckpt["total_jobs"] = total_fetched
                    save_muse_checkpoint(ckpt)
            except Exception as exc:
                logger.warning("Error fetching %s: %s", tag, exc)

    ckpt["total_jobs"] = total_fetched
    save_muse_checkpoint(ckpt)
    duration = time.time() - t0
    logger.info("Category collection complete: %s jobs fetched across %s pages in %.2fs (%.1f jobs/s)",
                total_fetched, pages_done, duration, total_fetched / max(duration, 0.001))

    # Run normalization
    logger.info("Running job normalization and deduplication...")
    from scripts.normalize_jobs import main as normalize_main
    normalize_main()

    return {"jobs": total_fetched, "pages": pages_done, "duration": round(duration, 2)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Bulk collect jobs from The Muse across segments")
    parser.add_argument("--target-jobs", type=int, default=90000, help="Target total jobs")
    parser.add_argument("--pages-per-segment", type=int, default=50, help="Max pages per (category, level)")
    parser.add_argument("--workers", type=int, default=12, help="Number of concurrent worker threads")
    args = parser.parse_args()
    run_bulk_collection(
        target_jobs=args.target_jobs,
        max_pages_per_segment=args.pages_per_segment,
        max_workers=args.workers,
    )
