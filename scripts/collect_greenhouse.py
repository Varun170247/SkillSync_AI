from pathlib import Path
import sys

import yaml
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from collectors.greenhouse import GreenhouseCollector
from storage.json_storage import save_raw
from utils.http_client import HttpClient
from utils.logger import get_logger

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    load_dotenv(ROOT / ".env")
    config = yaml.safe_load((ROOT / "config" / "companies.yaml").read_text(encoding="utf-8")) or {}
    logger = get_logger("collect_greenhouse")
    collector = GreenhouseCollector(HttpClient(), logger)
    for company in config.get("greenhouse", []):
        if not company.get("enabled", True):
            continue
        collected_at = collector.collected_at()
        try:
            payload = collector.collect(company)
            stamp = collected_at.replace(":", "").replace("+", "_")
            save_raw(ROOT / "data" / "raw" / "greenhouse" / f"{company['board_token']}_{stamp}.json", payload, {
                "source": "greenhouse", "company": company["name"], "source_identifier": company["board_token"],
                "collected_at": collected_at,
            })
        except Exception:
            logger.exception("Failed to collect Greenhouse jobs for %s", company["name"])


if __name__ == "__main__":
    main()