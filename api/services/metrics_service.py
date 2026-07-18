from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text

from api.services.db_service import create_db_engine


def _as_dict(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {"value": parsed}
        except json.JSONDecodeError:
            return {"raw": value}
    return {"value": value}


def list_metric_runs() -> list[dict[str, Any]]:
    engine = create_db_engine()
    sql = text(
        """
        SELECT run_name,
               recommender_name,
               cohort,
               promoted,
               metrics_json,
               report_path,
               source_json_path,
               created_at
        FROM evaluation_runs
        ORDER BY promoted DESC, created_at DESC, run_id DESC
        """
    )
    with engine.connect() as conn:
        rows = conn.execute(sql).mappings().all()

    return [
        {
            "run_name": str(row["run_name"]),
            "recommender_name": row["recommender_name"],
            "cohort": row["cohort"],
            "promoted": bool(row["promoted"]),
            "metrics": _as_dict(row["metrics_json"]),
            "report_path": row["report_path"],
            "source_json_path": row["source_json_path"],
            "created_at": row["created_at"].isoformat() if row["created_at"] else None,
        }
        for row in rows
    ]


def metric_notes() -> dict[str, str]:
    return {
        "candidate_generation": (
            "experiment-only, not promoted because near-full validation improved precision "
            "but reduced global coverage beyond the accepted threshold"
        ),
        "ranking_metrics": (
            "P@10 is strict under sparse held-out top-N evaluation; report NDCG@10, "
            "HitRate@10, Coverage, and cohort metrics alongside P@10"
        ),
    }
