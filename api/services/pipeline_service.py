from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_STATUS_PATH = ROOT / "reports" / "pipeline_status.json"


def pipeline_status_path() -> Path:
    configured = os.getenv("PIPELINE_STATUS_PATH")
    return Path(configured) if configured else DEFAULT_STATUS_PATH


def get_pipeline_status() -> dict[str, Any]:
    path = pipeline_status_path()
    if not path.exists():
        return {
            "status": "never_run",
            "run_id": None,
            "started_at": None,
            "finished_at": None,
            "updated_at": None,
            "duration_seconds": None,
            "counts_before": None,
            "counts_after": None,
            "stages": [],
            "schedule": {
                "enabled": True,
                "timezone": os.getenv("PIPELINE_TIMEZONE", "Asia/Bangkok"),
                "hour": int(os.getenv("PIPELINE_DAILY_HOUR", "2")),
                "minute": int(os.getenv("PIPELINE_DAILY_MINUTE", "0")),
            },
            "error": None,
            "status_file": str(path),
        }

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {
            "status": "unreadable",
            "run_id": None,
            "stages": [],
            "schedule": {"enabled": True},
            "error": f"{type(exc).__name__}: {exc}",
            "status_file": str(path),
        }

    payload.setdefault("status", "unknown")
    payload.setdefault("run_id", None)
    payload.setdefault("stages", [])
    payload.setdefault("schedule", {"enabled": True})
    payload.setdefault("error", None)
    payload["status_file"] = str(path)
    return payload
