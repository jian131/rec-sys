from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_required_project_files_exist():
    required = [
        "db/schema.sql",
        "models/domain_router_recommender.py",
        "models/content_engine.py",
        "requirements.txt",
        ".env.example",
        "docs/RUNBOOK.md",
        "docs/DEFENSE_NOTES.md",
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
    missing = [path for path in required if not (ROOT / path).exists()]
    assert not missing, f"Missing required files: {missing}"


def test_stable_model_artifact_paths_exist_or_are_documented():
    required_artifacts = [
        "models/model_weights/svd_anime.pkl",
        "models/model_weights/svd_movie.pkl",
    ]
    missing = [path for path in required_artifacts if not (ROOT / path).exists()]
    assert not missing, f"Missing stable domain SVD artifacts: {missing}"


def test_compose_contains_full_runtime_stack():
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    for service in ("postgres:", "api:", "streamlit:", "scheduler:"):
        assert service in compose
    assert "POSTGRES_PASSWORD: admin123" not in compose
