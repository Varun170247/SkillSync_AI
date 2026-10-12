from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any, Iterable


def save_raw(path: Path, payload: Any, metadata: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if str(path).endswith(".gz"):
        content = json.dumps({**metadata, "response": payload}, ensure_ascii=False).encode("utf-8")
        path.write_bytes(gzip.compress(content))
    else:
        path.write_text(json.dumps({**metadata, "response": payload}, indent=2, ensure_ascii=False), encoding="utf-8")


def iter_raw(path: Path) -> Iterable[dict[str, Any]]:
    for file_path in sorted(path.glob("*.json")):
        yield json.loads(file_path.read_text(encoding="utf-8"))
    for file_path in sorted(path.glob("*.json.gz")):
        with gzip.open(file_path, "rt", encoding="utf-8") as f:
            yield json.load(f)


def save_jsonl(path: Path, records: Iterable[dict[str, Any]]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("w", encoding="utf-8") as output:
        for record in records:
            output.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
            count += 1
    return count