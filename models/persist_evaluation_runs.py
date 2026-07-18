from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from sqlalchemy import create_engine, text


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SUMMARY = ROOT / "models" / "evaluation_persistence_summary.json"
DEFAULT_REPORT = ROOT / "reports" / "evaluation_persistence_report.md"
MIGRATION_PATH = ROOT / "db" / "migrations" / "20260530_add_llm_and_evaluation_tracking.sql"

DEFAULT_SOURCES = [
    ROOT / "models" / "evaluation_domain_router_results.json",
    ROOT / "models" / "evaluation_candidate_generation_full.json",
    ROOT / "models" / "evaluation_ranking_metrics.json",
    ROOT / "models" / "evaluation_results.json",
    ROOT / "models" / "evaluation_cohort_results.json",
]

REPORT_BY_JSON = {
    "evaluation_domain_router_results.json": ROOT / "reports" / "domain_router_evaluation_report.md",
    "evaluation_candidate_generation_full.json": ROOT / "reports" / "candidate_generation_full_report.md",
    "evaluation_ranking_metrics.json": ROOT / "reports" / "ranking_metrics_report.md",
    "evaluation_results.json": None,
    "evaluation_cohort_results.json": ROOT / "reports" / "cohort_evaluation_report.md",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def rel(path: Path | None) -> str | None:
    if path is None:
        return None
    try:
        return str(path.relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(path)


def connect_db():
    load_dotenv(ROOT / ".env")
    db_url = os.getenv("POSTGRES_URL")
    if not db_url:
        raise SystemExit("[ERROR] POSTGRES_URL is not configured in .env")
    return create_engine(db_url, pool_pre_ping=True)


def ensure_schema(engine) -> None:
    sql = text(
        """
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'public'
          AND table_name = 'evaluation_runs'
        """
    )
    with engine.connect() as conn:
        exists = conn.execute(sql).first() is not None
    if not exists:
        raise SystemExit(
            "[ERROR] Missing table evaluation_runs. "
            f"Apply migration first: psql \"$env:POSTGRES_URL\" -f {MIGRATION_PATH}"
        )


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        payload = json.load(handle)
    if not isinstance(payload, dict):
        raise ValueError(f"Expected JSON object in {path}")
    return payload


def infer_recommender_name(path: Path) -> str:
    name = path.name
    if "domain_router" in name:
        return "domain_router"
    if "candidate_generation" in name:
        return "candidate_generation_experiment"
    if "ranking_metrics" in name:
        return "domain_router_ranking_metrics"
    if "cohort" in name:
        return "cohort_evaluation"
    return "global_hybrid"


def infer_cohort(payload: dict[str, Any]) -> str:
    if "cohorts" in payload:
        return "multiple"
    if "methods" in payload:
        return "global"
    return str(payload.get("cohort") or "unknown")


def infer_promoted(path: Path, payload: dict[str, Any]) -> bool:
    if "candidate_generation" in path.name:
        if isinstance(payload.get("promotion"), dict):
            return bool(payload["promotion"].get("promoted"))
        if isinstance(payload.get("promotion_decision"), dict):
            return bool(payload["promotion_decision"].get("promoted"))
        return False
    return "domain_router" in path.name


def compact_metrics(payload: dict[str, Any]) -> dict[str, Any]:
    keys = [
        "generated_at",
        "mode",
        "config",
        "data",
        "overall_data",
        "best_hybrid_alpha",
        "methods",
        "cohorts",
        "global",
        "promotion",
        "promotion_decision",
    ]
    compact = {key: payload[key] for key in keys if key in payload}
    return compact or payload


def build_record(path: Path) -> dict[str, Any]:
    payload = load_json(path)
    report_path = REPORT_BY_JSON.get(path.name)
    if report_path is not None and not report_path.exists():
        report_path = None
    return {
        "run_name": path.stem,
        "recommender_name": infer_recommender_name(path),
        "cohort": infer_cohort(payload),
        "metrics_json": compact_metrics(payload),
        "report_path": rel(report_path),
        "source_json_path": rel(path),
        "promoted": infer_promoted(path, payload),
        "notes": "Persisted from existing evaluation artifact; metrics were not recomputed.",
    }


def existing_source_paths(engine) -> set[str]:
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT source_json_path FROM evaluation_runs")).scalars()
        return {str(row) for row in rows if row}


def insert_records(engine, records: list[dict], existing_paths: set[str]) -> tuple[int, int, int]:
    inserted = 0
    skipped_existing = 0
    errors = 0
    sql = text(
        """
        INSERT INTO evaluation_runs (
            run_name,
            recommender_name,
            cohort,
            metrics_json,
            report_path,
            source_json_path,
            promoted,
            notes
        )
        VALUES (
            :run_name,
            :recommender_name,
            :cohort,
            CAST(:metrics_json AS jsonb),
            :report_path,
            :source_json_path,
            :promoted,
            :notes
        )
        """
    )
    with engine.begin() as conn:
        for record in records:
            source_path = str(record["source_json_path"])
            if source_path in existing_paths:
                skipped_existing += 1
                continue
            payload = {**record, "metrics_json": json.dumps(record["metrics_json"], ensure_ascii=False)}
            try:
                conn.execute(sql, payload)
                inserted += 1
            except Exception as exc:  # pragma: no cover - defensive DB logging
                errors += 1
                print(f"[WARN] Failed {record['run_name']}: {type(exc).__name__}: {exc}")
    return inserted, skipped_existing, errors


def write_outputs(summary: dict, report_path: Path, summary_path: Path) -> None:
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    rows = [
        "# Evaluation Persistence Report",
        "",
        f"Generated at: {summary['generated_at']}",
        f"Mode: `{summary['mode']}`",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Source files found | {summary['source_files_found']} |",
        f"| Records prepared | {summary['records_prepared']} |",
        f"| Inserted | {summary['inserted']} |",
        f"| Skipped existing | {summary['skipped_existing']} |",
        f"| Missing sources | {summary['missing_sources']} |",
        f"| Errors | {summary['errors']} |",
        "",
        "## Prepared Runs",
        "",
        "| Run | Recommender | Cohort | Promoted | Source |",
        "|---|---|---|---:|---|",
    ]
    for record in summary["records"]:
        rows.append(
            f"| {record['run_name']} | {record['recommender_name']} | {record['cohort']} | "
            f"{record['promoted']} | `{record['source_json_path']}` |"
        )
    rows.append("")
    rows.append(f"Migration required: `{summary['migration_path']}`")
    report_path.write_text("\n".join(rows) + "\n", encoding="utf-8")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Persist evaluation JSON artifacts to DB")
    parser.add_argument("--execute", action="store_true", help="Write DB rows. Default is dry-run.")
    parser.add_argument("--dry-run", action="store_true", help="Explicit dry-run marker for readability.")
    parser.add_argument("--source", action="append", type=Path, help="Optional source JSON path; may be repeated.")
    args = parser.parse_args()

    source_paths = args.source if args.source else DEFAULT_SOURCES
    existing_sources = [path for path in source_paths if path.exists()]
    missing_sources = [path for path in source_paths if not path.exists()]
    records = [build_record(path) for path in existing_sources]

    engine = connect_db()
    ensure_schema(engine)
    existing_paths = existing_source_paths(engine)

    mode = "execute" if args.execute else "dry_run"
    inserted = 0
    skipped_existing = 0
    errors = 0
    if args.execute:
        inserted, skipped_existing, errors = insert_records(engine, records, existing_paths)
    else:
        inserted = sum(1 for record in records if str(record["source_json_path"]) not in existing_paths)
        skipped_existing = len(records) - inserted

    summary = {
        "generated_at": utc_now(),
        "mode": mode,
        "migration_path": str(MIGRATION_PATH),
        "source_files_found": len(existing_sources),
        "records_prepared": len(records),
        "inserted": inserted,
        "skipped_existing": skipped_existing,
        "missing_sources": len(missing_sources),
        "missing_source_paths": [str(path) for path in missing_sources],
        "errors": errors,
        "execute_required_for_db_write": not args.execute,
        "records": [
            {
                "run_name": record["run_name"],
                "recommender_name": record["recommender_name"],
                "cohort": record["cohort"],
                "promoted": record["promoted"],
                "source_json_path": record["source_json_path"],
            }
            for record in records
        ],
    }
    write_outputs(summary, DEFAULT_REPORT, DEFAULT_SUMMARY)

    print(f"Mode: {mode}")
    print(
        f"sources={summary['source_files_found']} prepared={summary['records_prepared']} "
        f"inserted={inserted} skipped_existing={skipped_existing} errors={errors}"
    )
    print(f"Report: {DEFAULT_REPORT}")
    print(f"Summary: {DEFAULT_SUMMARY}")


if __name__ == "__main__":
    main()
