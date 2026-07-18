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
DEFAULT_OUTPUT_DIR = ROOT / "models" / "translation_outputs"
DEFAULT_INPUT = DEFAULT_OUTPUT_DIR / "descriptions_vi.jsonl"
DEFAULT_OUTPUT = DEFAULT_OUTPUT_DIR / "dim_titles_description_vi_artifact.jsonl"
SUMMARY_OUTPUT = DEFAULT_OUTPUT_DIR / "description_vi_artifact_summary.json"
FALLBACK_SYNOPSIS = "Not available due to source API error"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def create_db_engine():
    load_dotenv(ROOT / ".env")
    db_url = os.getenv("POSTGRES_URL")
    if not db_url:
        raise SystemExit("[ERROR] POSTGRES_URL is not configured in .env")
    return create_engine(db_url, pool_pre_ping=True)


def iter_jsonl(path: Path):
    with path.open("r", encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as exc:
                raise SystemExit(f"[ERROR] Invalid JSONL at {path}:{line_no}: {exc}") from exc


def load_latest_translations(path: Path) -> dict[int, dict]:
    if not path.exists():
        raise SystemExit(f"[ERROR] Translation input not found: {path}")

    latest: dict[int, dict] = {}
    for record in iter_jsonl(path):
        title_id = int(record["title_id"])
        latest[title_id] = record
    return latest


def load_dim_titles(title_ids: list[int]) -> dict[int, dict]:
    if not title_ids:
        return {}

    engine = create_db_engine()
    sql = text(
        """
        SELECT title_id, primary_title, title_type, synopsis
        FROM dim_titles
        WHERE title_id = ANY(:title_ids)
        """
    )
    with engine.connect() as conn:
        rows = conn.execute(sql, {"title_ids": title_ids}).mappings().all()
    return {int(row["title_id"]): dict(row) for row in rows}


def count_eligible_titles() -> int:
    engine = create_db_engine()
    sql = text(
        """
        SELECT COUNT(*)
        FROM dim_titles
        WHERE synopsis IS NOT NULL
          AND btrim(synopsis) <> ''
          AND synopsis <> :fallback_synopsis
        """
    )
    with engine.connect() as conn:
        return int(conn.execute(sql, {"fallback_synopsis": FALLBACK_SYNOPSIS}).scalar() or 0)


def write_jsonl(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Prepare translated descriptions for persistence")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    translations = load_latest_translations(args.input)
    title_rows = load_dim_titles(sorted(translations))
    missing_title_ids = sorted(set(translations) - set(title_rows))

    artifact: list[dict] = []
    provider_counts = Counter()
    retry_total = 0
    skipped = 0

    for title_id, translation in sorted(translations.items()):
        title = title_rows.get(title_id)
        if not title:
            skipped += 1
            continue
        description_vi = str(translation.get("description_vi", "")).strip()
        if not description_vi:
            skipped += 1
            continue

        provider = translation.get("provider", "unknown")
        provider_counts[provider] += 1
        retry_total += int(translation.get("retry_count", 0) or 0)
        artifact.append(
            {
                "title_id": title_id,
                "primary_title": title["primary_title"],
                "title_type": title["title_type"],
                "description_vi": description_vi,
                "source_synopsis": title["synopsis"],
                "provider": provider,
                "model": translation.get("model", "unknown"),
                "translated_at": translation.get("translated_at"),
                "retry_count": int(translation.get("retry_count", 0) or 0),
                "artifact_created_at": utc_now(),
            }
        )

    write_jsonl(args.output, artifact)

    eligible_total = count_eligible_titles()
    summary = {
        "created_at": utc_now(),
        "input_file": str(args.input),
        "output_file": str(args.output),
        "eligible_titles": eligible_total,
        "input_translation_records": len(translations),
        "artifact_records": len(artifact),
        "missing_title_ids": missing_title_ids,
        "skipped_records": skipped,
        "provider_usage": dict(provider_counts),
        "retry_total": retry_total,
        "coverage_ratio": round(len(artifact) / eligible_total, 6) if eligible_total else 0,
        "persistence_mode": "artifact_only_no_schema_change",
    }
    SUMMARY_OUTPUT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        f"Prepared description_vi artifact: {len(artifact)}/{eligible_total} eligible titles "
        f"({summary['coverage_ratio']:.2%})",
        flush=True,
    )
    print(f"Provider usage: {dict(provider_counts)}", flush=True)
    print(f"Retry total: {retry_total}", flush=True)
    print(f"Output: {args.output}", flush=True)


if __name__ == "__main__":
    main()
