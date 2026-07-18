from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from sqlalchemy import text

from generate_descriptions import FALLBACK_SYNOPSIS, create_db_engine, load_environment, translate_synopsis


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_DIR = ROOT / "models" / "translation_outputs"
SUCCESS_FILE = "descriptions_vi.jsonl"
FAILURE_FILE = "descriptions_vi_failures.jsonl"
CHECKPOINT_FILE = "descriptions_vi_checkpoint.json"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def provider_model(provider: str) -> str:
    defaults = {
        "Groq": "llama-3.3-70b-versatile",
        "Gemini": "models/gemini-2.0-flash",
        "OpenRouter": "meta-llama/llama-3.1-70b-instruct",
    }
    env_names = {
        "Groq": "GROQ_MODEL",
        "Gemini": "GEMINI_MODEL",
        "OpenRouter": "OPENROUTER_MODEL",
    }
    env_name = env_names.get(provider)
    return os.getenv(env_name, defaults.get(provider, "unknown")) if env_name else "unknown"


def append_jsonl(path: Path, record: dict) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")


def load_processed_ids(path: Path) -> set[int]:
    if not path.exists():
        return set()

    processed: set[int] = set()
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            try:
                record = json.loads(line)
                processed.add(int(record["title_id"]))
            except (KeyError, ValueError, json.JSONDecodeError):
                continue
    return processed


def write_checkpoint(path: Path, **values) -> None:
    checkpoint = {"updated_at": utc_now(), **values}
    path.write_text(json.dumps(checkpoint, ensure_ascii=False, indent=2), encoding="utf-8")


def batched(items: list[dict], batch_size: int) -> Iterable[list[dict]]:
    for start in range(0, len(items), batch_size):
        yield items[start : start + batch_size]


def load_title_batch(limit: int | None, processed_ids: set[int]) -> list[dict]:
    engine = create_db_engine()
    sql = """
        SELECT title_id, primary_title, title_type, synopsis
        FROM dim_titles
        WHERE synopsis IS NOT NULL
          AND btrim(synopsis) <> ''
          AND synopsis <> :fallback_synopsis
        ORDER BY title_id
    """
    params = {"fallback_synopsis": FALLBACK_SYNOPSIS}
    if limit:
        sql += " LIMIT :limit"
        params["limit"] = limit + len(processed_ids)

    with engine.connect() as conn:
        rows = conn.execute(text(sql), params).mappings().all()

    titles = [dict(row) for row in rows if int(row["title_id"]) not in processed_ids]
    return titles[:limit] if limit else titles


def translate_with_retries(title: dict, max_retries: int, retry_sleep: float) -> tuple[dict | None, dict | None]:
    last_error = None
    for retry_count in range(max_retries + 1):
        try:
            result = translate_synopsis(title["synopsis"])
            record = {
                "title_id": int(title["title_id"]),
                "primary_title": title["primary_title"],
                "title_type": title["title_type"],
                "description_vi": result.text,
                "provider": result.provider,
                "model": provider_model(result.provider),
                "translated_at": utc_now(),
                "retry_count": retry_count,
            }
            return record, None
        except Exception as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            print(
                f"[WARN] title_id={title['title_id']} failed on retry_count={retry_count}: {last_error}",
                flush=True,
            )
            if retry_count < max_retries:
                time.sleep(retry_sleep)

    failure = {
        "title_id": int(title["title_id"]),
        "primary_title": title["primary_title"],
        "title_type": title["title_type"],
        "failed_at": utc_now(),
        "retry_count": max_retries,
        "error": last_error,
    }
    return None, failure


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Batch translate dim_titles synopsis values")
    parser.add_argument("--batch-size", type=int, default=50)
    parser.add_argument("--limit", type=int, default=None, help="Optional cap for test runs, e.g. 10")
    parser.add_argument("--max-retries", type=int, default=2)
    parser.add_argument("--retry-sleep", type=float, default=5.0)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()

    if args.batch_size <= 0:
        raise SystemExit("[ERROR] --batch-size must be positive")
    if args.limit is not None and args.limit <= 0:
        raise SystemExit("[ERROR] --limit must be positive")
    if args.max_retries < 0:
        raise SystemExit("[ERROR] --max-retries must be zero or positive")

    load_environment()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    success_path = args.output_dir / SUCCESS_FILE
    failure_path = args.output_dir / FAILURE_FILE
    checkpoint_path = args.output_dir / CHECKPOINT_FILE

    processed_ids = load_processed_ids(success_path)
    initial_processed_count = len(processed_ids)
    titles = load_title_batch(args.limit, processed_ids)
    print(
        f"Loaded {len(titles)} titles for translation "
        f"(already processed: {initial_processed_count}, batch_size={args.batch_size})",
        flush=True,
    )

    success_count = 0
    failure_count = 0
    last_title_id = None

    for batch_number, batch in enumerate(batched(titles, args.batch_size), 1):
        print(f"Starting batch {batch_number}: {len(batch)} titles", flush=True)
        for title in batch:
            last_title_id = int(title["title_id"])
            record, failure = translate_with_retries(title, args.max_retries, args.retry_sleep)
            if record:
                append_jsonl(success_path, record)
                success_count += 1
                print(
                    f"[OK] title_id={record['title_id']} provider={record['provider']} "
                    f"model={record['model']} retry_count={record['retry_count']}",
                    flush=True,
                )
            elif failure:
                append_jsonl(failure_path, failure)
                failure_count += 1
                print(f"[FAIL] title_id={failure['title_id']} error={failure['error']}", flush=True)

            write_checkpoint(
                checkpoint_path,
                last_title_id=last_title_id,
                success_count=success_count,
                failure_count=failure_count,
                initial_processed_count=initial_processed_count,
                cumulative_processed_count=initial_processed_count + success_count,
                total_selected=len(titles),
                output_file=str(success_path),
                failure_file=str(failure_path),
            )

    print(
        f"Batch translation complete: success={success_count}, failure={failure_count}, "
        f"cumulative_success={initial_processed_count + success_count}, output={success_path}",
        flush=True,
    )


if __name__ == "__main__":
    main()
