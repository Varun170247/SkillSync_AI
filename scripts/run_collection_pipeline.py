from __future__ import annotations

import json
from pathlib import Path
import sys
import time
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from collectors.greenhouse import GreenhouseCollector
from collectors.lever import LeverCollector
from collectors.scraper import WebScraperCollector
from normalizers.job_normalizer import normalize_greenhouse, normalize_lever, normalize_scraped, deduplicate
from utils.http_client import HttpClient
from utils.logger import get_logger

CONFIG_FILE = ROOT / "config" / "companies.yaml"
CHECKPOINT_FILE = ROOT / "data" / "checkpoints" / "collection_state.json"
RAW_DATA_DIR = ROOT / "data" / "raw"
NORMALIZED_FILE = ROOT / "data" / "normalized" / "jobs.jsonl"


def load_checkpoints() -> dict[str, dict]:
    if CHECKPOINT_FILE.exists():
        try:
            return json.loads(CHECKPOINT_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def save_checkpoint(state: dict[str, dict]) -> None:
    CHECKPOINT_FILE.parent.mkdir(parents=True, exist_ok=True)
    CHECKPOINT_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


from storage.json_storage import save_raw


def run_collection(resume: bool = True, force: bool = False, max_targets: int | None = None, muse_pages: int | None = None) -> dict[str, int]:
    logger = get_logger("run_collection_pipeline")
    logger.info("Starting scalable incremental collection pipeline (Phase 4)...")
    start_time = time.time()

    if not CONFIG_FILE.exists():
        logger.error("Configuration file %s not found.", CONFIG_FILE)
        return {"fetched": 0, "normalized": 0, "failed": 0}

    with CONFIG_FILE.open("r", encoding="utf-8") as f:
        config = yaml.safe_load(f) or {}

    http_client = HttpClient(timeout=30, retries=3, backoff=1.0, rate_limit_delay=0.25)
    greenhouse_collector = GreenhouseCollector(http_client, logger)
    lever_collector = LeverCollector(http_client, logger)

    checkpoints = load_checkpoints() if resume else {}

    raw_jobs_count = 0
    failed_sources = 0
    targets_processed = 0

    # 1. Greenhouse Targets
    for target in config.get("greenhouse", []):
        if max_targets and targets_processed >= max_targets:
            break
        if not target.get("enabled", True):
            continue
        cname = target["name"]
        token = target["board_token"]
        ckpt_key = f"greenhouse:{token}"

        if not force and ckpt_key in checkpoints and checkpoints[ckpt_key].get("status") in ("completed", "failed"):
            logger.info("Skipping already processed target (%s): %s", checkpoints[ckpt_key].get("status"), cname)
            continue

        try:
            collected_at = greenhouse_collector.collected_at()
            payload = greenhouse_collector.collect(target)
            jobs = payload.get("jobs", [])
            ts = collected_at.replace(":", "").replace("+", "_")
            raw_path = RAW_DATA_DIR / "greenhouse" / f"{token}_{ts}.json"
            save_raw(raw_path, payload, {
                "source": "greenhouse", "company": cname, "source_identifier": token,
                "collected_at": collected_at,
            })

            raw_jobs_count += len(jobs)
            targets_processed += 1
            checkpoints[ckpt_key] = {
                "status": "completed",
                "timestamp": collected_at,
                "job_count": len(jobs),
            }
            save_checkpoint(checkpoints)
        except Exception as exc:
            failed_sources += 1
            logger.warning("Failed collection for Greenhouse %s: %s", cname, exc)
            checkpoints[ckpt_key] = {"status": "failed", "error": str(exc), "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ")}
            save_checkpoint(checkpoints)

    # 2. Lever Targets
    for target in config.get("lever", []):
        if max_targets and targets_processed >= max_targets:
            break
        if not target.get("enabled", True):
            continue
        cname = target["name"]
        site = target["site"]
        ckpt_key = f"lever:{site}"

        if not force and ckpt_key in checkpoints and checkpoints[ckpt_key].get("status") in ("completed", "failed"):
            logger.info("Skipping already processed target (%s): %s", checkpoints[ckpt_key].get("status"), cname)
            continue

        try:
            collected_at = lever_collector.collected_at()
            jobs = lever_collector.collect(target)
            ts = collected_at.replace(":", "").replace("+", "_")
            raw_path = RAW_DATA_DIR / "lever" / f"{site}_{ts}.json"
            save_raw(raw_path, jobs, {
                "source": "lever", "company": cname, "source_identifier": site,
                "collected_at": collected_at,
            })

            raw_jobs_count += len(jobs)
            targets_processed += 1
            checkpoints[ckpt_key] = {
                "status": "completed",
                "timestamp": collected_at,
                "job_count": len(jobs),
            }
            save_checkpoint(checkpoints)
        except Exception as exc:
            failed_sources += 1
            logger.warning("Failed collection for Lever %s: %s", cname, exc)
            checkpoints[ckpt_key] = {"status": "failed", "error": str(exc), "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ")}
            save_checkpoint(checkpoints)

    # 3. The Muse Public Jobs Stream
    muse_target = config.get("muse", {})
    if muse_target.get("enabled", True):
        from collectors.muse import MuseCollector
        muse_collector = MuseCollector(http_client, logger)
        pages_to_fetch = muse_pages if muse_pages is not None else muse_target.get("max_pages", 0)
        if pages_to_fetch > 0:
            last_page = 0 if force else checkpoints.get("muse:pages", {}).get("last_page", 0)
            start_page = last_page + 1
            end_page = start_page + pages_to_fetch
            logger.info("Collecting from The Muse stream (pages %s to %s)...", start_page, end_page - 1)
            raw_muse_dir = RAW_DATA_DIR / "muse"
            raw_muse_dir.mkdir(parents=True, exist_ok=True)
            for page in range(start_page, end_page):
                try:
                    collected_at = muse_collector.collected_at()
                    payload = muse_collector.collect({"page": page})
                    jobs = payload.get("results", [])
                    if not jobs:
                        break
                    raw_path = raw_muse_dir / f"page_{page}.json"
                    save_raw(raw_path, payload, {
                        "source": "muse", "company": "TheMuse", "source_identifier": f"page_{page}",
                        "collected_at": collected_at
                    })
                    raw_jobs_count += len(jobs)
                    targets_processed += 1
                    checkpoints["muse:pages"] = {
                        "status": "in_progress",
                        "last_page": page,
                        "job_count": checkpoints.get("muse:pages", {}).get("job_count", 0) + len(jobs)
                    }
                    if page % 25 == 0:
                        save_checkpoint(checkpoints)
                except Exception as exc:
                    logger.warning("Error fetching Muse page %s: %s", page, exc)
                    break
            save_checkpoint(checkpoints)

    # Normalization step
    logger.info("Running job normalization and deduplication...")
    from scripts.normalize_jobs import main as normalize_main
    normalize_main()

    duration = time.time() - start_time
    logger.info("Collection and normalization finished: fetched %s raw jobs across %s targets in %.2fs",
                raw_jobs_count, targets_processed, duration)
    return {"fetched": raw_jobs_count, "targets": targets_processed, "failed": failed_sources, "duration": round(duration, 2)}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Run scalable job collection pipeline")
    parser.add_argument("--max-targets", type=int, default=None, help="Max number of new company targets to collect")
    parser.add_argument("--muse-pages", type=int, default=None, help="Number of pages to collect from The Muse (20 jobs/page)")
    parser.add_argument("--force", action="store_true", help="Force re-collection of targets")
    parser.add_argument("--no-resume", action="store_true", help="Do not resume from checkpoint")
    args = parser.parse_args()
    run_collection(resume=not args.no_resume, force=args.force, max_targets=args.max_targets, muse_pages=args.muse_pages)

