from argparse import Namespace
from pathlib import Path

from api.services.pipeline_service import get_pipeline_status
from scripts.run_daily_pipeline import build_stages


def pipeline_args(**overrides):
    values = {
        "skip_metadata": False,
        "skip_patch": False,
        "skip_health_check": False,
        "patch_limit": 100,
        "translation_limit": 25,
        "translation_batch_size": 25,
        "max_attempts": 3,
    }
    values.update(overrides)
    return Namespace(**values)


def test_daily_pipeline_stage_order_and_bounded_translation():
    stages = build_stages(pipeline_args())
    assert [stage.name for stage in stages] == [
        "metadata_refresh",
        "patch_missing_metadata",
        "translate_new_synopses",
        "persist_translations",
        "safe_check",
    ]
    translation = stages[2]
    assert "--limit" in translation.command
    assert "25" in translation.command
    assert all("API_KEY" not in part for stage in stages for part in stage.command)


def test_daily_pipeline_can_skip_external_work():
    stages = build_stages(
        pipeline_args(skip_metadata=True, skip_patch=True, translation_limit=0)
    )
    assert [stage.name for stage in stages] == ["safe_check"]


def test_pipeline_status_missing_file(monkeypatch, tmp_path: Path):
    missing = tmp_path / "pipeline_status.json"
    monkeypatch.setenv("PIPELINE_STATUS_PATH", str(missing))
    payload = get_pipeline_status()
    assert payload["status"] == "never_run"
    assert payload["stages"] == []
    assert payload["schedule"]["enabled"] is True


def test_pipeline_status_reads_valid_artifact(monkeypatch, tmp_path: Path):
    status_path = tmp_path / "pipeline_status.json"
    status_path.write_text(
        '{"status":"success","run_id":"test-run","stages":[],"schedule":{"enabled":true}}',
        encoding="utf-8",
    )
    monkeypatch.setenv("PIPELINE_STATUS_PATH", str(status_path))
    payload = get_pipeline_status()
    assert payload["status"] == "success"
    assert payload["run_id"] == "test-run"
