from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "models" / "translation_outputs" / "descriptions_vi.jsonl"
DEFAULT_SUMMARY = ROOT / "models" / "translation_outputs" / "description_vi_persistence_summary.json"
DEFAULT_REPORT = ROOT / "reports" / "description_vi_persistence_report.md"
MIGRATION_PATH = ROOT / "db" / "migrations" / "20260530_add_llm_and_evaluation_tracking.sql"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect_db():
    load_dotenv(ROOT / ".env")
    db_url = os.getenv("POSTGRES_URL")
    if not db_url:
        raise SystemExit("[ERROR] POSTGRES_URL is not configured in .env")
    return create_engine(db_url, pool_pre_ping=True)


def iter_jsonl(path: Path):
    if not path.exists():
        raise SystemExit(f"[ERROR] Translation JSONL not found: {path}")

    with path.open("r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as exc:
                raise SystemExit(f"[ERROR] Invalid JSON at {path}:{line_no}: {exc}") from exc


def load_latest_records(path: Path, limit: int | None) -> list[dict]:
    latest: dict[int, dict] = {}
    for record in iter_jsonl(path):
        try:
            title_id = int(record["title_id"])
        except (KeyError, TypeError, ValueError):
            continue
        latest[title_id] = record

    rows = [latest[title_id] for title_id in sorted(latest)]
    return rows[:limit] if limit else rows


def ensure_schema(engine) -> None:
    sql = text(
        """
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'public'
          AND table_name = 'title_descriptions_vi'
        """
    )
    with engine.connect() as conn:
        exists = conn.execute(sql).first() is not None
    if not exists:
        raise SystemExit(
            "[ERROR] Missing table title_descriptions_vi. "
            f"Apply migration first: psql \"$env:POSTGRES_URL\" -f {MIGRATION_PATH}"
        )


def load_valid_title_ids(engine, title_ids: list[int]) -> set[int]:
    if not title_ids:
        return set()
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT title_id FROM dim_titles WHERE title_id = ANY(:title_ids)"),
            {"title_ids": title_ids},
        ).scalars()
        return {int(row) for row in rows}


def load_existing_description_ids(engine, title_ids: list[int]) -> set[int]:
    if not title_ids:
        return set()
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT title_id FROM title_descriptions_vi WHERE title_id = ANY(:title_ids)"),
            {"title_ids": title_ids},
        ).scalars()
        return {int(row) for row in rows}


def normalize_record(record: dict, source_artifact: Path) -> dict | None:
    description_vi = str(record.get("description_vi", "")).strip()
    if not description_vi:
        return None
    try:
        title_id = int(record["title_id"])
    except (KeyError, TypeError, ValueError):
        return None
    return {
        "title_id": title_id,
        "description_vi": description_vi,
        "provider": str(record.get("provider") or "unknown")[:50],
        "model": str(record.get("model") or "unknown")[:100],
        "source_artifact": str(source_artifact.relative_to(ROOT)).replace("\\", "/")[:255],
        "generated_at": record.get("translated_at"),
    }


def persist_records(engine, records: list[dict], existing_ids: set[int]) -> tuple[int, int, int]:
    inserted = 0
    updated = 0
    errors = 0
    sql = text(
        """
        INSERT INTO title_descriptions_vi (
            title_id,
            description_vi,
            provider,
            model,
            source_artifact,
            generated_at,
            updated_at
        )
        VALUES (
            :title_id,
            :description_vi,
            :provider,
            :model,
            :source_artifact,
            CAST(:generated_at AS timestamp),
            CURRENT_TIMESTAMP
        )
        ON CONFLICT (title_id) DO UPDATE SET
            description_vi = EXCLUDED.description_vi,
            provider = EXCLUDED.provider,
            model = EXCLUDED.model,
            source_artifact = EXCLUDED.source_artifact,
            generated_at = EXCLUDED.generated_at,
            updated_at = CURRENT_TIMESTAMP
        """
    )
    with engine.begin() as conn:
        for record in records:
            try:
                conn.execute(sql, record)
                if int(record["title_id"]) in existing_ids:
                    updated += 1
                else:
                    inserted += 1
            except Exception as exc:  # pragma: no cover - defensive DB logging
                errors += 1
                print(f"[WARN] Failed title_id={record.get('title_id')}: {type(exc).__name__}: {exc}")
    return inserted, updated, errors


def write_outputs(summary: dict, report_path: Path, summary_path: Path) -> None:
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    report = [
        "# Description VI Persistence Report",
        "",
        f"Generated at: {summary['generated_at']}",
        f"Mode: `{summary['mode']}`",
        "",
        "| Metric | Value |",
        "|---|---:|",
        f"| Records read | {summary['records_read']} |",
        f"| Normalized records | {summary['normalized_records']} |",
        f"| Matched title_id | {summary['matched_title_ids']} |",
        f"| Inserted | {summary['inserted']} |",
        f"| Updated | {summary['updated']} |",
        f"| Skipped | {summary['skipped']} |",
        f"| Errors | {summary['errors']} |",
        "",
        f"Input: `{summary['input_file']}`",
        f"Migration required: `{summary['migration_path']}`",
    ]
    report_path.write_text("\n".join(report) + "\n", encoding="utf-8")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Persist description_vi artifacts to DB")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--execute", action="store_true", help="Write DB rows. Default is dry-run.")
    parser.add_argument("--dry-run", action="store_true", help="Explicit dry-run marker for readability.")
    args = parser.parse_args()

    if args.limit is not None and args.limit <= 0:
        raise SystemExit("[ERROR] --limit must be positive")

    records_raw = load_latest_records(args.input, args.limit)
    normalized = [row for row in (normalize_record(record, args.input) for record in records_raw) if row]
    provider_counts = Counter(record["provider"] for record in normalized)

    engine = connect_db()
    ensure_schema(engine)

    title_ids = [int(record["title_id"]) for record in normalized]
    valid_title_ids = load_valid_title_ids(engine, title_ids)
    existing_ids = load_existing_description_ids(engine, title_ids)
    valid_records = [record for record in normalized if int(record["title_id"]) in valid_title_ids]
    skipped = len(records_raw) - len(valid_records)

    inserted = 0
    updated = 0
    errors = 0
    mode = "execute" if args.execute else "dry_run"
    if args.execute:
        inserted, updated, errors = persist_records(engine, valid_records, existing_ids)
    else:
        inserted = sum(1 for record in valid_records if int(record["title_id"]) not in existing_ids)
        updated = sum(1 for record in valid_records if int(record["title_id"]) in existing_ids)

    summary = {
        "generated_at": utc_now(),
        "mode": mode,
        "input_file": str(args.input),
        "migration_path": str(MIGRATION_PATH),
        "records_read": len(records_raw),
        "normalized_records": len(normalized),
        "matched_title_ids": len(valid_records),
        "inserted": inserted,
        "updated": updated,
        "skipped": skipped,
        "errors": errors,
        "provider_usage": dict(provider_counts),
        "execute_required_for_db_write": not args.execute,
    }
    write_outputs(summary, DEFAULT_REPORT, DEFAULT_SUMMARY)

    print(f"Mode: {mode}")
    print(
        f"records_read={summary['records_read']} matched={summary['matched_title_ids']} "
        f"inserted={inserted} updated={updated} skipped={skipped} errors={errors}"
    )
    print(f"Report: {DEFAULT_REPORT}")
    print(f"Summary: {DEFAULT_SUMMARY}")


if __name__ == "__main__":
    main()
