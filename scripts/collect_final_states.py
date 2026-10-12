from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
import gzip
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

RAW_MUSE_DIR = ROOT / "data" / "raw" / "muse"
MUSE_BASE_URL = "https://www.themuse.com/api/public/jobs"

STATES = [
    "Virginia",
    "North Carolina",
    "Ohio",
    "Michigan",
    "New Jersey",
    "Indiana",
    "Maryland",
    "Wisconsin",
    "Minnesota",
    "Tennessee",
    "Missouri",
    "Arizona",
    "Connecticut",
    "Utah",
    "Illinois",
    "Pennsylvania",
    "Georgia",
    "Massachusetts",
    "Colorado",
    "Washington",
    "Texas",
    "Florida",
    "California",
    "New York",
]


def _safe_name(text: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_").lower()


def fetch_state_page(state: str, page: int) -> int:
    slug = f"state_{_safe_name(state)}_p{page}"
    gz_path = RAW_MUSE_DIR / f"{slug}.json.gz"
    json_path = RAW_MUSE_DIR / f"{slug}.json"
    if gz_path.exists() or json_path.exists():
        return 0

    url = f"{MUSE_BASE_URL}?location={urllib.parse.quote_plus(state)}&page={page}"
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
            time.sleep(0.3 * (attempt + 1))
        except Exception:
            time.sleep(0.3 * (attempt + 1))
    return 0


def main() -> None:
    logger = get_logger("collect_final_states")
    RAW_MUSE_DIR.mkdir(parents=True, exist_ok=True)
    logger.info("Collecting final state batches to exceed 90,000 unique jobs...")

    t0 = time.time()
    total_fetched = 0
    pages_done = 0

    futures_dict = {}
    with ThreadPoolExecutor(max_workers=20) as pool:
        for state in STATES:
            for page in range(1, 98):
                f = pool.submit(fetch_state_page, state, page)
                futures_dict[f] = f"{state}:{page}"

        logger.info("Submitted %s tasks across %s states.", len(futures_dict), len(STATES))
        for future in as_completed(futures_dict):
            try:
                res = future.result()
                if res > 0:
                    total_fetched += res
                    pages_done += 1
            except Exception as e:
                logger.warning("Error: %s", e)

    duration = time.time() - t0
    logger.info("Fetched %s raw jobs across %s pages in %.2fs.", total_fetched, pages_done, duration)

    logger.info("Running parallel normalization...")
    from scripts.normalize_jobs import main as normalize_main
    normalize_main()


if __name__ == "__main__":
    main()
