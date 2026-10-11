from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from collectors.lever import LeverCollector
from kafka_pipeline.producers.base_producer import BaseJobProducer
from normalizers.job_normalizer import normalize_lever
from utils.http_client import HttpClient
from utils.logger import get_logger

ROOT = Path(__file__).resolve().parents[2]


class LeverJobProducer(BaseJobProducer):
    """Produces job events from Lever postings into Kafka."""

    def stream_jobs(self, config_path: Path = ROOT / "config" / "companies.yaml") -> int:
        config = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
        collector = LeverCollector(HttpClient(), get_logger("LeverCollector"))
        companies = [c for c in config.get("lever", []) if c.get("enabled", True)]

        self.logger.info("Starting streaming for %s Lever companies...", len(companies))
        total_streamed = 0

        for company in companies:
            collected_at = collector.collected_at()
            try:
                payload = collector.collect(company)
                jobs = normalize_lever(payload, company=company["name"], collected_at=collected_at)
                for job in jobs:
                    self.publish_job(job, source="lever")
                    total_streamed += 1
                self.logger.info("Published %s jobs to Kafka for %s", len(jobs), company["name"])
            except Exception as err:
                self.logger.exception("Failed to collect & stream Lever jobs for %s: %s", company["name"], err)

        self.flush()
        self.logger.info("Lever streaming complete. Total events sent: %s", total_streamed)
        return total_streamed
