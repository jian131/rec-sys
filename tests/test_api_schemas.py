from api.schemas import (
    HealthResponse,
    MetricsResponse,
    PipelineStatusResponse,
    SearchResponse,
    StatusResponse,
)


def test_api_schema_imports_and_minimal_models():
    assert HealthResponse().status == "ok"
    assert SearchResponse(query="naruto", limit=5, items=[]).items == []
    assert MetricsResponse(runs=[]).stable_recommender == "domain_router"

    status = StatusResponse(
        db_reachable=False,
        model_files={"svd_anime": False, "svd_movie": False},
    )
    assert status.candidate_generation.experiment_only is True
    assert status.candidate_generation.promoted is False

    pipeline = PipelineStatusResponse(status="never_run")
    assert pipeline.schedule.enabled is True
    assert pipeline.stages == []
