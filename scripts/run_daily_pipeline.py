from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text


ROOT = Path(__file__).resolve().parents[1]
REPORTS_DIR = ROOT / "reports"
RUNS_DIR = REPORTS_DIR / "pipeline_runs"
STATUS_PATH = REPORTS_DIR / "pipeline_status.json"
LOCK_PATH = REPORTS_DIR / ".pipeline.lock"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def atomic_write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)


def relative_path(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except ValueError:
        return str(path)


@dataclass(frozen=True)
class Stage:
    name: str
    command: list[str]
    max_attempts: int


@dataclass
class StageResult:
    name: str
    status: str
    attempts: int
    return_code: int | None
    started_at: str
    finished_at: str
    duration_seconds: float
    log_file: str
    error: str | None = None


class PipelineLocked(RuntimeError):
    pass


class PipelineLock:
    def __enter__(self):
        REPORTS_DIR.mkdir(parents=True, exist_ok=True)
        try:
            descriptor = os.open(LOCK_PATH, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError as exc:
            raise PipelineLocked(f"Pipeline lock already exists: {LOCK_PATH}") from exc
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(f"pid={os.getpid()}\nstarted_at={utc_now()}\n")
        return self

    def __exit__(self, exc_type, exc, traceback):
        LOCK_PATH.unlink(missing_ok=True)


def database_counts() -> dict[str, int] | None:
    load_dotenv(ROOT / ".env")
    database_url = os.getenv("POSTGRES_URL")
    if not database_url:
        return None
    try:
        engine = create_engine(database_url, pool_pre_ping=True)
        with engine.connect() as connection:
            return {
                "dim_titles": int(connection.execute(text("SELECT COUNT(*) FROM dim_titles")).scalar() or 0),
                "fact_ratings": int(
                    connection.execute(text("SELECT COUNT(*) FROM fact_ratings")).scalar() or 0
                ),
                "missing_genres": int(
                    connection.execute(
                        text(
                            "SELECT COUNT(*) FROM dim_titles "
                            "WHERE genres IS NULL OR jsonb_array_length(genres) = 0"
                        )
                    ).scalar()
                    or 0
                ),
                "missing_synopsis": int(
                    connection.execute(
                        text(
                            "SELECT COUNT(*) FROM dim_titles "
                            "WHERE synopsis IS NULL OR btrim(synopsis) = ''"
                        )
                    ).scalar()
                    or 0
                ),
                "title_descriptions_vi": int(
                    connection.execute(
                        text(
                            "SELECT CASE WHEN to_regclass('public.title_descriptions_vi') IS NULL "
                            "THEN 0 ELSE (SELECT COUNT(*) FROM title_descriptions_vi) END"
                        )
                    ).scalar()
                    or 0
                ),
            }
    except Exception:
        return None


def build_stages(args: argparse.Namespace) -> list[Stage]:
    python = sys.executable
    stages: list[Stage] = []
    if not args.skip_metadata:
        stages.append(Stage("metadata_refresh", [python, str(ROOT / "run_etl.py"), "--daily"], args.max_attempts))
    if not args.skip_patch:
        stages.append(
            Stage(
                "patch_missing_metadata",
                [python, str(ROOT / "etl" / "patch_missing.py"), "--limit", str(args.patch_limit)],
                args.max_attempts,
            )
        )
    if args.translation_limit > 0:
        stages.append(
            Stage(
                "translate_new_synopses",
                [
                    python,
                    str(ROOT / "models" / "batch_translate_descriptions.py"),
                    "--limit",
                    str(args.translation_limit),
                    "--batch-size",
                    str(args.translation_batch_size),
                    "--max-retries",
                    "2",
                ],
                args.max_attempts,
            )
        )
        stages.append(
            Stage(
                "persist_translations",
                [python, str(ROOT / "models" / "persist_description_vi_to_db.py"), "--execute"],
                1,
            )
        )
    if not args.skip_health_check:
        stages.append(Stage("safe_check", [python, str(ROOT / "scripts" / "safe_check.py")], 1))
    return stages


def run_stage(stage: Stage, run_id: str, retry_base_seconds: float) -> StageResult:
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    log_path = RUNS_DIR / f"{run_id}_{stage.name}.log"
    started_at = utc_now()
    started_monotonic = time.monotonic()
    last_return_code: int | None = None
    last_error: str | None = None

    with log_path.open("a", encoding="utf-8") as log_handle:
        for attempt in range(1, stage.max_attempts + 1):
            log_handle.write(f"\n[{utc_now()}] attempt={attempt}/{stage.max_attempts}\n")
            log_handle.flush()
            try:
                completed = subprocess.run(
                    stage.command,
                    cwd=ROOT,
                    stdout=log_handle,
                    stderr=subprocess.STDOUT,
                    text=True,
                    check=False,
                )
                last_return_code = int(completed.returncode)
                if completed.returncode == 0:
                    return StageResult(
                        name=stage.name,
                        status="success",
                        attempts=attempt,
                        return_code=last_return_code,
                        started_at=started_at,
                        finished_at=utc_now(),
                        duration_seconds=round(time.monotonic() - started_monotonic, 3),
                        log_file=relative_path(log_path),
                    )
                last_error = f"Command exited with code {completed.returncode}"
            except Exception as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                last_return_code = None

            if attempt < stage.max_attempts:
                wait_seconds = min(retry_base_seconds * (2 ** (attempt - 1)), 60.0)
                log_handle.write(f"[{utc_now()}] retrying_in_seconds={wait_seconds:g}\n")
                log_handle.flush()
                time.sleep(wait_seconds)

    return StageResult(
        name=stage.name,
        status="failed",
        attempts=stage.max_attempts,
        return_code=last_return_code,
        started_at=started_at,
        finished_at=utc_now(),
        duration_seconds=round(time.monotonic() - started_monotonic, 3),
        log_file=relative_path(log_path),
        error=last_error,
    )


def pipeline_status(run_id: str, status: str, started_at: str, **values) -> dict:
    return {
        "run_id": run_id,
        "status": status,
        "started_at": started_at,
        "updated_at": utc_now(),
        "schedule": {
            "enabled": True,
            "timezone": os.getenv("PIPELINE_TIMEZONE", "Asia/Bangkok"),
            "hour": int(os.getenv("PIPELINE_DAILY_HOUR", "2")),
            "minute": int(os.getenv("PIPELINE_DAILY_MINUTE", "0")),
        },
        **values,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the incremental HybridRec daily pipeline")
    parser.add_argument("--execute", action="store_true", help="Execute stages. Default prints a dry-run plan.")
    parser.add_argument("--patch-limit", type=int, default=100)
    parser.add_argument(
        "--translation-limit",
        type=int,
        default=int(os.getenv("PIPELINE_TRANSLATION_LIMIT", "25")),
    )
    parser.add_argument("--translation-batch-size", type=int, default=25)
    parser.add_argument("--max-attempts", type=int, default=3)
    parser.add_argument("--retry-base-seconds", type=float, default=10.0)
    parser.add_argument("--skip-metadata", action="store_true")
    parser.add_argument("--skip-patch", action="store_true")
    parser.add_argument("--skip-health-check", action="store_true")
    args = parser.parse_args()
    if args.patch_limit <= 0:
        parser.error("--patch-limit must be positive")
    if args.translation_limit < 0:
        parser.error("--translation-limit must be zero or positive")
    if args.translation_batch_size <= 0:
        parser.error("--translation-batch-size must be positive")
    if args.max_attempts <= 0:
        parser.error("--max-attempts must be positive")
    if args.retry_base_seconds < 0:
        parser.error("--retry-base-seconds must be zero or positive")
    return args


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    load_dotenv(ROOT / ".env")
    args = parse_args()
    stages = build_stages(args)
    if not args.execute:
        print("Dry-run only. Add --execute to run the following stages:")
        for stage in stages:
            print(f"- {stage.name}: {' '.join(stage.command)} (max_attempts={stage.max_attempts})")
        return 0

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    started_at = utc_now()
    started_monotonic = time.monotonic()
    try:
        with PipelineLock():
            counts_before = database_counts()
            status_payload = pipeline_status(
                run_id,
                "running",
                started_at,
                finished_at=None,
                duration_seconds=None,
                counts_before=counts_before,
                counts_after=None,
                stages=[],
                error=None,
            )
            atomic_write_json(STATUS_PATH, status_payload)

            results: list[StageResult] = []
            final_status = "success"
            final_error = None
            for stage in stages:
                print(f"[PIPELINE] Starting stage: {stage.name}", flush=True)
                result = run_stage(stage, run_id, args.retry_base_seconds)
                results.append(result)
                status_payload = pipeline_status(
                    run_id,
                    "running" if result.status == "success" else "failed",
                    started_at,
                    finished_at=None,
                    duration_seconds=round(time.monotonic() - started_monotonic, 3),
                    counts_before=counts_before,
                    counts_after=None,
                    stages=[asdict(item) for item in results],
                    error=result.error,
                )
                atomic_write_json(STATUS_PATH, status_payload)
                if result.status != "success":
                    final_status = "failed"
                    final_error = f"Stage {stage.name} failed: {result.error}"
                    break

            final_payload = pipeline_status(
                run_id,
                final_status,
                started_at,
                finished_at=utc_now(),
                duration_seconds=round(time.monotonic() - started_monotonic, 3),
                counts_before=counts_before,
                counts_after=database_counts(),
                stages=[asdict(item) for item in results],
                error=final_error,
            )
            atomic_write_json(STATUS_PATH, final_payload)
            print(f"[PIPELINE] status={final_status} report={STATUS_PATH}", flush=True)
            return 0 if final_status == "success" else 1
    except PipelineLocked as exc:
        print(f"[PIPELINE] skipped: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
