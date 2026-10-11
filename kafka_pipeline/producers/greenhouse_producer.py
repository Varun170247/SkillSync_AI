from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from collectors.greenhouse import GreenhouseCollector
from kafka_pipeline.producers.base_producer import BaseJobProducer
from normalizers.job_normalizer import normalize_greenhouse
from utils.http_client import HttpClient
from utils.logger import get_logger

ROOT = Path(__file__).resolve().parents[2]


class GreenhouseJobProducer(BaseJobProducer):
    """Produces job events from Greenhouse boards into Kafka."""

    def stream_jobs(self, config_path: Path = ROOT / "config" / "companies.yaml") -> int:
        config = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
        collector = GreenhouseCollector(HttpClient(), get_logger("GreenhouseCollector"))
        companies = [c for c in config.get("greenhouse", []) if c.get("enabled", True)]

        self.logger.info("Starting streaming for %s Greenhouse companies...", len(companies))
        total_streamed = 0

        for company in companies:
            collected_at = collector.collected_at()
            try:
                payload = collector.collect(company)
                jobs = normalize_greenhouse(payload, company=company["name"], collected_at=collected_at)
                for job in jobs:
                    self.publish_job(job, source="greenhouse")
                    total_streamed += 1
                self.logger.info("Published %s jobs to Kafka for %s", len(jobs), company["name"])
            except Exception as err:
                self.logger.exception("Failed to collect & stream Greenhouse jobs for %s: %s", company["name"], err)

        self.flush()
        self.logger.info("Greenhouse streaming complete. Total events sent: %s", total_streamed)
        return total_streamed
