from __future__ import annotations

import json
import os
from pathlib import Path

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = [
    "db/schema.sql",
    "db/migrations/20260530_add_llm_and_evaluation_tracking.sql",
    "models/domain_router_recommender.py",
    "models/content_engine.py",
    "models/model_weights/svd_anime.pkl",
    "models/model_weights/svd_movie.pkl",
    "reports/domain_router_evaluation_report.md",
    "reports/candidate_generation_full_report.md",
    "docs/RUNBOOK.md",
    "docs/DEFENSE_NOTES.md",
    ".env.example",
    "api/main.py",
    "api/schemas.py",
    "api/services/db_service.py",
    "api/services/recommender_service.py",
    "api/services/metrics_service.py",
    "api/services/pipeline_service.py",
    "app/streamlit_app.py",
    "scripts/run_daily_pipeline.py",
    "scripts/scheduler.py",
    "Dockerfile",
    ".dockerignore",
    "docker-compose.yml",
]

OPTIONAL_ARTIFACTS = [
    "models/translation_outputs/descriptions_vi.jsonl",
    "models/translation_outputs/description_vi_artifact_summary.json",
    "models/evaluation_domain_router_results.json",
    "models/evaluation_candidate_generation_full.json",
]

EXPECTED_ENV_KEYS = [
    "POSTGRES_URL",
    "TMDB_API_KEY",
    "TMDB_READ_ACCESS_TOKEN",
    "JIKAN_API_BASE_URL",
    "GEMINI_API_KEY",
    "GROQ_API_KEY",
    "OPENROUTER_API_KEY",
    "PIPELINE_TIMEZONE",
    "PIPELINE_DAILY_HOUR",
    "PIPELINE_DAILY_MINUTE",
]


def status_line(ok: bool, label: str, detail: str = "") -> None:
    marker = "OK" if ok else "WARN"
    suffix = f" - {detail}" if detail else ""
    print(f"[{marker}] {label}{suffix}")


def check_files() -> tuple[int, int]:
    missing = 0
    for relative in REQUIRED_FILES:
        exists = (ROOT / relative).exists()
        status_line(exists, relative)
        missing += 0 if exists else 1

    for relative in OPTIONAL_ARTIFACTS:
        exists = (ROOT / relative).exists()
        status_line(exists, f"optional {relative}")
    return len(REQUIRED_FILES), missing


def check_env() -> None:
    load_dotenv(ROOT / ".env")
    present = [key for key in EXPECTED_ENV_KEYS if os.getenv(key)]
    missing = [key for key in EXPECTED_ENV_KEYS if not os.getenv(key)]
    status_line(True, "env key names checked", f"present={len(present)}, missing={len(missing)}")
    if missing:
        print("[WARN] Missing env keys:", ", ".join(missing))


def check_translation_summary() -> None:
    path = ROOT / "models" / "translation_outputs" / "description_vi_artifact_summary.json"
    if not path.exists():
        status_line(False, "translation summary", "missing")
        return
    data = json.loads(path.read_text(encoding="utf-8"))
    status_line(
        True,
        "translation summary",
        f"artifact_records={data.get('artifact_records')}, eligible={data.get('eligible_titles')}",
    )


def check_db() -> None:
    db_url = os.getenv("POSTGRES_URL")
    if not db_url:
        status_line(False, "db connectivity", "POSTGRES_URL not configured")
        return

    try:
        from sqlalchemy import create_engine, text

        engine = create_engine(db_url, pool_pre_ping=True)
        with engine.connect() as conn:
            title_count = conn.execute(text("SELECT COUNT(*) FROM dim_titles")).scalar()
            rating_count = conn.execute(text("SELECT COUNT(*) FROM fact_ratings")).scalar()
            title_descriptions_exists = conn.execute(
                text("SELECT to_regclass('public.title_descriptions_vi') IS NOT NULL")
            ).scalar()
            evaluation_runs_exists = conn.execute(
                text("SELECT to_regclass('public.evaluation_runs') IS NOT NULL")
            ).scalar()
            description_view_exists = conn.execute(
                text("SELECT to_regclass('public.dim_titles_with_description_vi') IS NOT NULL")
            ).scalar()
            description_count = None
            evaluation_count = None
            if title_descriptions_exists:
                description_count = conn.execute(text("SELECT COUNT(*) FROM title_descriptions_vi")).scalar()
            if evaluation_runs_exists:
                evaluation_count = conn.execute(text("SELECT COUNT(*) FROM evaluation_runs")).scalar()
        status_line(True, "db connectivity", f"dim_titles={title_count}, fact_ratings={rating_count}")
        status_line(
            bool(title_descriptions_exists),
            "title_descriptions_vi",
            "missing" if not title_descriptions_exists else f"rows={description_count}",
        )
        status_line(
            bool(evaluation_runs_exists),
            "evaluation_runs",
            "missing" if not evaluation_runs_exists else f"rows={evaluation_count}",
        )
        status_line(
            bool(description_view_exists),
            "dim_titles_with_description_vi view",
            "exists" if description_view_exists else "missing",
        )
    except Exception as exc:
        status_line(False, "db connectivity", f"{type(exc).__name__}: {exc}")


def main() -> None:
    print("HybridRec safe check")
    print(f"Root: {ROOT}")
    total, missing = check_files()
    check_env()
    check_translation_summary()
    check_db()
    status_line(missing == 0, "required file check", f"{total - missing}/{total} present")


if __name__ == "__main__":
    main()
