"""Publish a complete JSON file in a single filesystem operation."""
import json
from pathlib import Path
from tempfile import NamedTemporaryFile


def write_json_atomic(target: Path, data: dict) -> None:
    payload = json.dumps(data, ensure_ascii=False, indent=1)
    write_bytes_atomic(target, payload.encode("utf-8"))


def write_bytes_atomic(target: Path, payload: bytes) -> None:
    with NamedTemporaryFile(dir=target.parent, suffix=".tmp", delete=False) as temp:
        path = Path(temp.name)
    try:
        path.write_bytes(payload)
        path.replace(target)
    finally:
        path.unlink(missing_ok=True)
