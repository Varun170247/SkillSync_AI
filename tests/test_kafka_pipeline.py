from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock

from kafka_pipeline.consumers.raw_job_consumer import RawJobConsumer
from kafka_pipeline.producers.base_producer import BaseJobProducer
from kafka_pipeline.serializers import create_job_event, deserialize_json, serialize_json
from models.job import Job


def test_serialization_roundtrip():
    sample_data = {
        "job_id": "test-123",
        "company": "TestCorp",
        "timestamp": datetime(2026, 10, 11, 12, 0, 0, tzinfo=timezone.utc),
    }
    raw_bytes = serialize_json(sample_data)
    assert isinstance(raw_bytes, bytes)

    decoded = deserialize_json(raw_bytes)
    assert decoded["job_id"] == "test-123"
    assert decoded["company"] == "TestCorp"
    assert "2026-10-11T12:00:00" in decoded["timestamp"]


def test_create_job_event_envelope():
    job = Job(
        job_id="sha256-hash",
        source_job_id="101",
        source="greenhouse",
        company="Stripe",
        title="Software Engineer",
        description_summary="Engineering role at Stripe.",
        collected_at=datetime.now(timezone.utc),
    )
    event = create_job_event(job, source="greenhouse")

    assert event["event_type"] == "job.collected"
    assert event["source"] == "greenhouse"
    assert event["job_id"] == "sha256-hash"
    assert event["payload"]["title"] == "Software Engineer"
    assert "event_id" in event
    assert "emitted_at" in event


def test_base_job_producer_with_mock():
    mock_kafka = MagicMock()
    mock_future = MagicMock()
    mock_kafka.send.return_value = mock_future

    producer = BaseJobProducer(topic="test.jobs", producer=mock_kafka)

    job_dict = {"job_id": "job-abc", "company": "Figma", "title": "Product Designer"}
    producer.publish_job(job_dict, source="lever")

    assert producer.published_count == 1
    mock_kafka.send.assert_called_once()
    args, kwargs = mock_kafka.send.call_args
    assert args[0] == "test.jobs"
    assert kwargs["key"] == "job-abc"
    assert kwargs["value"]["payload"]["company"] == "Figma"


def test_raw_job_consumer_processes_record(tmp_path: Path):
    mock_kafka_consumer = MagicMock()
    out_file = tmp_path / "consumed.jsonl"

    consumer = RawJobConsumer(
        topic="test.jobs",
        group_id="test-group",
        save_to_disk=True,
        output_path=out_file,
        consumer=mock_kafka_consumer,
    )

    mock_record = MagicMock()
    mock_record.offset = 42
    mock_record.value = {
        "event_id": "evt-1",
        "source": "greenhouse",
        "payload": {
            "job_id": "job-99",
            "company": "Datadog",
            "title": "Site Reliability Engineer",
        },
    }

    consumer.process_message(mock_record)

    assert out_file.exists()
    content = out_file.read_text(encoding="utf-8")
    assert "Site Reliability Engineer" in content
    assert "Datadog" in content
