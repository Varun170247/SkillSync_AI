from __future__ import annotations

import signal
import sys
import time
from typing import Any

from kafka import KafkaConsumer

from kafka_pipeline.config import get_kafka_settings
from kafka_pipeline.serializers import deserialize_json
from utils.logger import get_logger


class BaseJobConsumer:
    """Base class for reading job streaming events from Apache Kafka."""

    def __init__(
        self,
        topic: str | None = None,
        group_id: str | None = None,
        consumer: KafkaConsumer | None = None,
    ) -> None:
        self.settings = get_kafka_settings()
        self.topic = topic or self.settings.topic_jobs_raw
        self.group_id = group_id or self.settings.consumer_group
        self.logger = get_logger(self.__class__.__name__)
        self._external_consumer = consumer is not None
        self.consumer = consumer or self._create_consumer()
        self.running = True
        self.processed_count = 0
        self.failed_count = 0

        # Register termination signal handlers
        signal.signal(signal.SIGINT, self._handle_signal)
        signal.signal(signal.SIGTERM, self._handle_signal)

    def _create_consumer(self) -> KafkaConsumer:
        self.logger.info("Connecting Kafka Consumer to %s on topic '%s'...", self.settings.bootstrap_servers, self.topic)
        return KafkaConsumer(
            self.topic,
            bootstrap_servers=self.settings.servers_list,
            group_id=self.group_id,
            auto_offset_reset="earliest",
            enable_auto_commit=True,
            auto_commit_interval_ms=1000,
            value_deserializer=deserialize_json,
            key_deserializer=lambda k: k.decode("utf-8") if k else None,
            consumer_timeout_ms=5000,
        )

    def _handle_signal(self, signum: int, frame: Any) -> None:
        self.logger.info("Shutdown signal received (%s). Stopping consumer loop...", signum)
        self.running = False

    def process_message(self, message: Any) -> None:
        """Override this method in subclasses to process event payloads."""
        raise NotImplementedError

    def start_listening(self, max_messages: int | None = None, poll_timeout_ms: int = 1000) -> int:
        self.logger.info("Listening for events on topic '%s' (group: '%s')...", self.topic, self.group_id)
        start_time = time.time()

        while self.running:
            try:
                # Poll for messages
                records = self.consumer.poll(timeout_ms=poll_timeout_ms)
                if not records:
                    continue

                for topic_partition, batch in records.items():
                    for record in batch:
                        try:
                            self.process_message(record)
                            self.processed_count += 1
                        except Exception as err:
                            self.failed_count += 1
                            self.logger.exception("Failed to process record offset %s: %s", record.offset, err)

                        if max_messages and self.processed_count >= max_messages:
                            self.logger.info("Reached maximum requested messages (%s). Stopping.", max_messages)
                            self.running = False
                            break
                    if not self.running:
                        break

            except Exception as loop_err:
                if self.running:
                    self.logger.error("Consumer polling error: %s", loop_err)
                    time.sleep(1)

        duration = time.time() - start_time
        self.logger.info(
            "Consumer stopped. Processed: %s, Failed: %s, Elapsed: %.2fs",
            self.processed_count,
            self.failed_count,
            duration,
        )
        self.close()
        return self.processed_count

    def close(self) -> None:
        if self.consumer and not self._external_consumer:
            self.consumer.close()
            self.logger.info("Kafka Consumer connection closed.")
