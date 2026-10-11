from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any


def default_json_serializer(obj: Any) -> str:
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, uuid.UUID):
        return str(obj)
    return str(obj)


def serialize_json(data: Any) -> bytes:
    """Serializes a dictionary or Pydantic model into UTF-8 JSON bytes."""
    if hasattr(data, "model_dump"):
        data = data.model_dump(mode="json")
    return json.dumps(data, default=default_json_serializer, ensure_ascii=False).encode("utf-8")


def deserialize_json(payload: bytes) -> dict[str, Any]:
    """Deserializes UTF-8 JSON bytes into a Python dictionary."""
    return json.loads(payload.decode("utf-8"))


def create_job_event(job: dict[str, Any] | Any, source: str) -> dict[str, Any]:
    """Wraps a job record into a standard streaming event envelope."""
    payload_dict = job.model_dump(mode="json") if hasattr(job, "model_dump") else job
    job_id = payload_dict.get("job_id") or str(uuid.uuid4())

    return {
        "event_id": str(uuid.uuid4()),
        "event_type": "job.collected",
        "source": source,
        "job_id": job_id,
        "emitted_at": datetime.now(timezone.utc).isoformat(),
        "payload": payload_dict,
    }
