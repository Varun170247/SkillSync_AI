from pathlib import Path
import sys

import yaml
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from normalizers.job_normalizer import deduplicate, normalize_greenhouse, normalize_lever, normalize_scraped
from storage.json_storage import iter_raw, save_jsonl
from utils.logger import get_logger

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    load_dotenv(ROOT / ".env")
    config = yaml.safe_load((ROOT / "config" / "companies.yaml").read_text(encoding="utf-8")) or {}
    names = {("greenhouse", c["board_token"]): c["name"] for c in config.get("greenhouse", [])}
    names.update({("lever", c["site"]): c["name"] for c in config.get("lever", [])})
    names.update({("scraped", c["career_url"]): c["name"] for c in config.get("scraped", [])})
    jobs = []
    for source in ("greenhouse", "lever", "scraped"):
        for raw in iter_raw(ROOT / "data" / "raw" / source):
            company = raw.get("company") or names.get((source, raw["source_identifier"]), raw["source_identifier"])
            if source == "greenhouse":
                jobs.extend(normalize_greenhouse(raw["response"], company, raw["collected_at"]))
            elif source == "lever":
                jobs.extend(normalize_lever(raw["response"], company, raw["collected_at"]))
            elif source == "scraped":
                jobs.extend(normalize_scraped(raw["response"], company, raw["collected_at"]))
    count = save_jsonl(ROOT / "data" / "normalized" / "jobs.jsonl", [job.model_dump(mode="json") for job in deduplicate(jobs)])
    get_logger("normalize_jobs").info("Wrote %s unique normalized jobs", count)


if __name__ == "__main__":
    main()