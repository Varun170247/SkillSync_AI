from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]


class KafkaSettings:
    def __init__(self) -> None:
        load_dotenv(ROOT / ".env")
        self.bootstrap_servers: str = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
        self.topic_jobs_raw: str = os.getenv("KAFKA_TOPIC_JOBS_RAW", "jobs.raw")
        self.consumer_group: str = os.getenv("KAFKA_CONSUMER_GROUP", "skillsync-job-processors")
        self.client_id: str = os.getenv("KAFKA_CLIENT_ID", "skillsync-kafka")

    @property
    def servers_list(self) -> list[str]:
        return [s.strip() for s in self.bootstrap_servers.split(",") if s.strip()]


def get_kafka_settings() -> KafkaSettings:
    return KafkaSettings()
