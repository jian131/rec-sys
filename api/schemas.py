from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str = "hybridrec-api"
    version: str = "mvp"


class StatusCounts(BaseModel):
    dim_titles: int | None = None
    fact_ratings: int | None = None
    title_descriptions_vi: int | None = None
    evaluation_runs: int | None = None


class ModelFilesStatus(BaseModel):
    svd_anime: bool
    svd_movie: bool


class CandidateGenerationStatus(BaseModel):
    experiment_only: bool = True
    promoted: bool = False


class StatusResponse(BaseModel):
    db_reachable: bool
    counts: StatusCounts = Field(default_factory=StatusCounts)
    dim_titles_with_description_vi_exists: bool = False
    model_files: ModelFilesStatus
    stable_recommender: str = "models/domain_router_recommender.py"
    candidate_generation: CandidateGenerationStatus = Field(default_factory=CandidateGenerationStatus)
    error: str | None = None


class PipelineScheduleStatus(BaseModel):
    enabled: bool = True
    timezone: str | None = None
    hour: int | None = None
    minute: int | None = None


class PipelineStageStatus(BaseModel):
    name: str
    status: str
    attempts: int = 0
    return_code: int | None = None
    started_at: str | None = None
    finished_at: str | None = None
    duration_seconds: float | None = None
    log_file: str | None = None
    error: str | None = None


class PipelineStatusResponse(BaseModel):
    status: str
    run_id: str | None = None
    started_at: str | None = None
    finished_at: str | None = None
    updated_at: str | None = None
    duration_seconds: float | None = None
    counts_before: dict[str, int] | None = None
    counts_after: dict[str, int] | None = None
    stages: list[PipelineStageStatus] = Field(default_factory=list)
    schedule: PipelineScheduleStatus = Field(default_factory=PipelineScheduleStatus)
    error: str | None = None
    status_file: str | None = None


class TitleItem(BaseModel):
    title_id: int
    title: str
    title_type: str | None = None
    title_type_label: str | None = None
    genres: Any = None
    genres_label: str | None = None
    synopsis: str | None = None
    description_vi: str | None = None
    poster_url: str | None = None
    popularity_score: float | None = None


class SearchResponse(BaseModel):
    query: str
    limit: int
    title_type: str | None = None
    items: list[TitleItem]


class RecommendationItem(BaseModel):
    title_id: int
    title: str
    title_type: str | None = None
    title_type_label: str | None = None
    score: float | None = None
    score_label: str | None = None
    genres: Any = None
    genres_label: str | None = None
    description_vi: str | None = None
    poster_url: str | None = None
    reason: str = "domain_router"
    reason_label: str | None = None


class UserRecommendationResponse(BaseModel):
    user_key: str
    top_n: int
    recommender: str = "domain_router"
    items: list[RecommendationItem]


class SimilarRecommendationResponse(BaseModel):
    seed_title_id: int
    top_n: int
    recommender: str = "content_engine"
    items: list[RecommendationItem]


class OnboardingRating(BaseModel):
    title_id: int
    rating: float


class OnboardingRecommendRequest(BaseModel):
    ratings: list[OnboardingRating]
    top_n: int = Field(default=10, ge=1, le=20)
    domain: str | None = None


class OnboardingCandidatesResponse(BaseModel):
    domain: str = "mixed"
    limit: int
    items: list[TitleItem]


class OnboardingRecommendationResponse(BaseModel):
    recommender: str = "cold_start_content_profile"
    domain: str = "mixed"
    rated_count: int
    positive_seed_count: int
    top_n: int
    items: list[RecommendationItem]


class MetricRun(BaseModel):
    run_name: str
    recommender_name: str | None = None
    cohort: str | None = None
    promoted: bool = False
    metrics: dict[str, Any] = Field(default_factory=dict)
    report_path: str | None = None
    source_json_path: str | None = None
    created_at: str | None = None


class MetricsResponse(BaseModel):
    stable_recommender: str = "domain_router"
    runs: list[MetricRun]
    notes: dict[str, str] = Field(default_factory=dict)
    db_reachable: bool = True
    error: str | None = None
