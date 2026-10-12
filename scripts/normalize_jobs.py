from concurrent.futures import ThreadPoolExecutor
import gzip
import json
from pathlib import Path
import sys

import yaml
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from normalizers.job_normalizer import (
    deduplicate,
    normalize_greenhouse,
    normalize_lever,
    normalize_scraped,
    normalize_muse,
)
from storage.json_storage import save_jsonl
from utils.logger import get_logger

ROOT = Path(__file__).resolve().parents[1]


def parse_raw_file(file_path: Path, source: str, names: dict) -> list[dict]:
    try:
        if file_path.suffix == ".gz":
            with gzip.open(file_path, "rt", encoding="utf-8") as f:
                raw = json.load(f)
        else:
            raw = json.loads(file_path.read_text(encoding="utf-8"))

        company = raw.get("company") or names.get((source, raw.get("source_identifier", "")), raw.get("source_identifier", "Unknown"))
        job_models = []
        if source == "greenhouse":
            job_models = normalize_greenhouse(raw["response"], company, raw["collected_at"])
        elif source == "lever":
            job_models = normalize_lever(raw["response"], company, raw["collected_at"])
        elif source == "scraped":
            job_models = normalize_scraped(raw["response"], company, raw["collected_at"])
        elif source == "muse":
            job_models = normalize_muse(raw["response"], company, raw["collected_at"])
        return [j.model_dump(mode="json") for j in job_models]
    except Exception:
        pass
    return []


def main() -> None:
    load_dotenv(ROOT / ".env")
    config = yaml.safe_load((ROOT / "config" / "companies.yaml").read_text(encoding="utf-8")) or {}
    names = {("greenhouse", c["board_token"]): c["name"] for c in config.get("greenhouse", [])}
    names.update({("lever", c["site"]): c["name"] for c in config.get("lever", [])})
    names.update({("scraped", c["career_url"]): c["name"] for c in config.get("scraped", [])})

    tasks = []
    for source in ("greenhouse", "lever", "scraped", "muse"):
        source_dir = ROOT / "data" / "raw" / source
        if not source_dir.exists():
            continue
        seen_stems = set()
        for fp in sorted(source_dir.glob("*.json.gz")):
            stem = fp.name.replace(".json.gz", "")
            seen_stems.add(stem)
            tasks.append((fp, source))
        for fp in sorted(source_dir.glob("*.json")):
            stem = fp.stem
            if stem not in seen_stems:
                tasks.append((fp, source))

    unique_jobs: dict[str, dict] = {}
    with ThreadPoolExecutor(max_workers=16) as pool:
        futures = [pool.submit(parse_raw_file, fp, src, names) for fp, src in tasks]
        for f in futures:
            for job in f.result():
                jid = job["job_id"]
                if jid not in unique_jobs:
                    unique_jobs[jid] = job

    out_file = ROOT / "data" / "normalized" / "jobs.jsonl"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with out_file.open("w", encoding="utf-8") as f:
        for job in unique_jobs.values():
            f.write(json.dumps(job, ensure_ascii=False) + "\n")

    count = len(unique_jobs)
    get_logger("normalize_jobs").info("Wrote %s unique normalized jobs", count)


if __name__ == "__main__":
    main()