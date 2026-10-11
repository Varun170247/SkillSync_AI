import json

from storage.json_storage import save_jsonl, save_raw


def test_storage_writes_raw_and_jsonl(tmp_path):
    raw_path = tmp_path / "raw" / "payload.json"
    save_raw(raw_path, {"jobs": []}, {"source": "greenhouse"})
    assert json.loads(raw_path.read_text())["response"] == {"jobs": []}

    output = tmp_path / "jobs.jsonl"
    assert save_jsonl(output, [{"job_id": "1"}, {"job_id": "2"}]) == 2
    assert len(output.read_text().splitlines()) == 2