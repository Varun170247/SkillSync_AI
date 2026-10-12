from __future__ import annotations

import time
from unittest.mock import MagicMock, patch
import pytest

from utils.http_client import HttpClient
from collectors.lever import LeverCollector
from storage.database import upsert_job_with_snapshot, record_pipeline_run


def test_http_client_rate_limiting():
    client = HttpClient(rate_limit_delay=0.05)
    mock_resp = MagicMock()
    mock_resp.status_code = 200

    with patch.object(client.session, "get", return_value=mock_resp):
        t0 = time.time()
        client.get("https://example.com/api1")
        client.get("https://example.com/api2")
        elapsed = time.time() - t0
        assert elapsed >= 0.04


def test_http_client_429_retry_handling():
    client = HttpClient(retries=2, backoff=0.01)
    resp_429 = MagicMock()
    resp_429.status_code = 429
    resp_429.headers = {"Retry-After": "0.02"}

    resp_200 = MagicMock()
    resp_200.status_code = 200

    with patch.object(client.session, "get", side_effect=[resp_429, resp_200]):
        resp = client.get("https://example.com/retry-test")
        assert resp.status_code == 200


def test_lever_pagination_loop():
    mock_client = MagicMock()
    mock_logger = MagicMock()
    collector = LeverCollector(http_client=mock_client, logger=mock_logger)

    batch1 = [{"id": f"job_{i}", "text": f"Role {i}"} for i in range(100)]
    batch2 = [{"id": f"job_{i}", "text": f"Role {i}"} for i in range(100, 130)]

    mock_client.get_json.side_effect = [batch1, batch2]
    jobs = collector.collect({"name": "Spotify", "site": "spotify"}, page_limit=100)

    assert len(jobs) == 130
    assert mock_client.get_json.call_count == 2


def test_upsert_job_snapshot_logic():
    mock_cursor = MagicMock()
    job_payload = {
        "job_id": "test_sha_123",
        "source_job_id": "123",
        "source": "greenhouse",
        "title": "Backend Engineer",
        "location": "Remote",
        "description": "Python, SQL, Kafka",
        "description_summary": "Backend role",
        "employment_type": "Full-time",
        "department": "Engineering",
        "team": "Core",
        "job_url": "https://example.com/job",
        "apply_url": "https://example.com/apply",
        "salary_text": "$150k",
        "posted_at": None,
        "updated_at": None,
        "collected_at": "2026-10-12T00:00:00Z"
    }

    # Case 1: New record
    mock_cursor.fetchone.return_value = None
    res1 = upsert_job_with_snapshot(mock_cursor, job_payload, company_id=1)
    assert res1 == "inserted"

    # Case 2: Unchanged record
    mock_cursor.fetchone.return_value = ("Backend Engineer", "Remote", "Python, SQL, Kafka")
    res2 = upsert_job_with_snapshot(mock_cursor, job_payload, company_id=1)
    assert res2 == "unchanged"

    # Case 3: Updated content
    mock_cursor.fetchone.return_value = ("Backend Engineer", "Remote", "Old description")
    res3 = upsert_job_with_snapshot(mock_cursor, job_payload, company_id=1)
    assert res3 == "updated"


def test_record_pipeline_run():
    mock_cursor = MagicMock()
    mock_cursor.fetchone.return_value = (42,)

    metrics = {
        "stage": "load_postgres",
        "source": "test_source",
        "records_fetched": 100,
        "records_normalized": 100,
        "records_inserted": 80,
        "records_updated": 10,
        "records_duplicate": 10,
        "records_failed": 0,
        "duration_seconds": 1.25,
        "status": "completed",
        "error_message": None,
    }
    run_id = record_pipeline_run(mock_cursor, metrics)
    assert run_id == 42
    assert mock_cursor.execute.called
