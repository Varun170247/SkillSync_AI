# Phase 3: Apache Kafka Event Streaming Implementation Plan

**Goal:** Implement the distributed event-streaming layer using Apache Kafka (KRaft mode). Build modular Kafka Producers for Greenhouse, Lever, and Web Scraped job sources that stream raw job events into the `jobs.raw` topic, and a resilient Kafka Consumer that processes the event stream.

**Architecture:**
- **Kafka Broker**: Apache Kafka 3.8+ running in KRaft mode (no ZooKeeper dependency).
- **Producers**: Modular producers for each job source (`greenhouse_producer.py`, `lever_producer.py`, `scraper_producer.py`) inheriting from `BaseJobProducer`.
- **Topic**: `jobs.raw` configured with 3 partitions for horizontal scalability.
- **Serialization**: Standard UTF-8 JSON serialization with deterministic hashing and timestamp preservation.
- **Consumers**: Group-aware Kafka consumer (`raw_job_consumer.py`) reading the stream with automatic offset management and batch handling.
- **Testing**: Unit tests validating message serialization, envelope contracts, and producer/consumer handlers with mocked Kafka interfaces.

**Tech Stack:**
- Apache Kafka 3.8 (KRaft) via Docker Compose
- Python 3.11+ / 3.12+
- `kafka-python-ng` (Python 3.12+ compatible)
- Pydantic v2
- pytest

---

### Task 1: Dependencies, Environment, and Docker Compose

**Files:**
- Modify: `requirements.txt` (add `kafka-python-ng>=2.2.0`)
- Modify: `.env.example` and `.env` (add `KAFKA_BOOTSTRAP_SERVERS`, `KAFKA_TOPIC_JOBS_RAW`, `KAFKA_CONSUMER_GROUP`)
- Modify: `docker-compose.yml` (add `apache/kafka:3.8.0` in KRaft mode)

---

### Task 2: Kafka Configuration and Serialization Layer

**Files:**
- Create: `kafka_pipeline/__init__.py`
- Create: `kafka_pipeline/config.py`
- Create: `kafka_pipeline/serializers.py`

**Capabilities:**
- Centralized configuration reading from environment variables with sensible defaults.
- Safe JSON serializer and deserializer handling datetimes, UUIDs, and UTF-8 encoding.
- Structured Event Envelope definition for `jobs.raw`.

---

### Task 3: Kafka Producer Architecture

**Files:**
- Create: `kafka_pipeline/producers/__init__.py`
- Create: `kafka_pipeline/producers/base_producer.py`
- Create: `kafka_pipeline/producers/greenhouse_producer.py`
- Create: `kafka_pipeline/producers/lever_producer.py`
- Create: `kafka_pipeline/producers/scraper_producer.py`
- Create: `scripts/run_kafka_producer.py`

**Capabilities:**
- Reusable `BaseJobProducer` managing Kafka client connection, delivery callbacks, batch flushing, and error metrics.
- Source-specific producers fetching from collectors and publishing each job posting as an event to `jobs.raw`.
- Unified CLI runner supporting `--source all`, `--source greenhouse`, `--source lever`, or `--source scraped`.

---

### Task 4: Kafka Consumer Architecture

**Files:**
- Create: `kafka_pipeline/consumers/__init__.py`
- Create: `kafka_pipeline/consumers/base_consumer.py`
- Create: `kafka_pipeline/consumers/raw_job_consumer.py`
- Create: `scripts/run_kafka_consumer.py`

**Capabilities:**
- `BaseJobConsumer` with graceful signal handling (Ctrl+C), offset commitment, and error recovery.
- `RawJobConsumer` listening to `jobs.raw`, counting messages, validating fields, and tracking throughput.

---

### Task 5: Unit Tests

**Files:**
- Create: `tests/test_kafka_pipeline.py`

**Capabilities:**
- Test JSON serialization and deserialization.
- Test message envelope creation.
- Test producer record formatting and key assignment.
- Test consumer message decoding and error handling without requiring a live broker.

---

### Task 6: Documentation and Verification

**Files:**
- Modify: `README.md`
