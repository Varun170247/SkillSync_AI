from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from collectors.scraper import WebScraperCollector
from kafka_pipeline.producers.base_producer import BaseJobProducer
from normalizers.job_normalizer import normalize_scraped
from utils.http_client import HttpClient
from utils.logger import get_logger

ROOT = Path(__file__).resolve().parents[2]


class ScraperJobProducer(BaseJobProducer):
    """Produces job events from web scraped HTML career boards into Kafka."""

    def stream_jobs(self, config_path: Path = ROOT / "config" / "companies.yaml") -> int:
        config = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
        collector = WebScraperCollector(HttpClient(), get_logger("WebScraperCollector"))
        sources = [c for c in config.get("scraped", []) if c.get("enabled", True)]

        self.logger.info("Starting streaming for %s scraped sources...", len(sources))
        total_streamed = 0

        for source_cfg in sources:
            collected_at = collector.collected_at()
            try:
                payload = collector.collect(source_cfg)
                jobs = normalize_scraped(payload, company=source_cfg["name"], collected_at=collected_at)
                for job in jobs:
                    self.publish_job(job, source="scraped")
                    total_streamed += 1
                self.logger.info("Published %s scraped jobs to Kafka for %s", len(jobs), source_cfg["name"])
            except Exception as err:
                self.logger.exception("Failed to scrape & stream jobs for %s: %s", source_cfg["name"], err)

        self.flush()
        self.logger.info("Scraper streaming complete. Total events sent: %s", total_streamed)
        return total_streamed
