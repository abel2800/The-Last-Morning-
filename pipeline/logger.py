import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import resolve_project_path


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_run_id() -> str:
    return uuid.uuid4().hex


def log_run(entry: dict[str, Any], log_path: str | Path = "runs.jsonl") -> None:
    path = Path(log_path)
    path = path if path.is_absolute() else resolve_project_path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    record = dict(entry)
    record.setdefault("timestamp", utc_now())
    record.setdefault("success", False)
    record.setdefault("estimated_cost", "unknown")
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
