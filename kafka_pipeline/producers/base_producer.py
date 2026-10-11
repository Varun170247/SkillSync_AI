from __future__ import annotations

import time
from typing import Any, Iterable

from kafka import KafkaProducer

from kafka_pipeline.config import get_kafka_settings
from kafka_pipeline.serializers import create_job_event, serialize_json
from utils.logger import get_logger


class BaseJobProducer:
    """Base class for streaming job posting events to Apache Kafka."""

    def __init__(self, topic: str | None = None, producer: KafkaProducer | None = None) -> None:
        self.settings = get_kafka_settings()
        self.topic = topic or self.settings.topic_jobs_raw
        self.logger = get_logger(self.__class__.__name__)
        self._external_producer = producer is not None
        self.producer = producer or self._create_producer()
        self.published_count = 0
        self.failed_count = 0

    def _create_producer(self) -> KafkaProducer:
        self.logger.info("Connecting Kafka Producer to %s...", self.settings.bootstrap_servers)
        return KafkaProducer(
            bootstrap_servers=self.settings.servers_list,
            client_id=f"{self.settings.client_id}-producer",
            key_serializer=lambda k: str(k).encode("utf-8") if k else None,
            value_serializer=serialize_json,
            acks="all",
            retries=3,
            linger_ms=10,
            batch_size=16384,
        )

    def publish_job(self, job: dict[str, Any] | Any, source: str) -> None:
        event = create_job_event(job, source=source)
        routing_key = event.get("job_id") or source

        try:
            future = self.producer.send(self.topic, key=routing_key, value=event)
            # Optional non-blocking callback handling
            future.add_errback(self._on_send_error, event)
            self.published_count += 1
        except Exception as err:
            self.failed_count += 1
            self.logger.error("Failed to publish job event %s: %s", routing_key, err)
            raise

    def publish_batch(self, jobs: Iterable[dict[str, Any] | Any], source: str) -> int:
        count = 0
        for job in jobs:
            self.publish_job(job, source=source)
            count += 1
        self.flush()
        return count

    def _on_send_error(self, exc: Exception, event: dict[str, Any]) -> None:
        self.failed_count += 1
        self.logger.error("Asynchronous send failed for event %s: %s", event.get("job_id"), exc)

    def flush(self) -> None:
        if self.producer:
            self.producer.flush()

    def close(self) -> None:
        if self.producer and not self._external_producer:
            self.producer.flush()
            self.producer.close()
            self.logger.info("Kafka Producer closed. Total published: %s, failed: %s", self.published_count, self.failed_count)
