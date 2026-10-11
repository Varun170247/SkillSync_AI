from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from kafka_pipeline.consumers.base_consumer import BaseJobConsumer

ROOT = Path(__file__).resolve().parents[2]
CONSUMED_LOG_DIR = ROOT / "data" / "consumed"


class RawJobConsumer(BaseJobConsumer):
    """Processes raw job postings streamed through the jobs.raw Kafka topic."""

    def __init__(
        self,
        topic: str | None = None,
        group_id: str | None = None,
        save_to_disk: bool = True,
        output_path: Path | None = None,
        consumer: Any = None,
    ) -> None:
        super().__init__(topic=topic, group_id=group_id, consumer=consumer)
        self.save_to_disk = save_to_disk
        self.output_path = output_path or (CONSUMED_LOG_DIR / "jobs_stream.jsonl")
        if self.save_to_disk:
            self.output_path.parent.mkdir(parents=True, exist_ok=True)

    def process_message(self, record: Any) -> None:
        event = record.value
        if not isinstance(event, dict):
            self.logger.warning("Skipping non-dict event payload at offset %s", record.offset)
            return

        payload = event.get("payload") or {}
        source = event.get("source", "unknown")
        company = payload.get("company", "Unknown")
        title = payload.get("title", "Unknown Role")
        job_id = payload.get("job_id", "N/A")

        self.logger.info(
            "[STREAM RECEIVED] Offset: %s | Source: %s | Company: %s | Title: %s",
            record.offset,
            source,
            company,
            title,
        )

        if self.save_to_disk:
            with self.output_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")
