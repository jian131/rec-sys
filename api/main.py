from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from api.schemas import (
    CandidateGenerationStatus,
    HealthResponse,
    MetricsResponse,
    ModelFilesStatus,
    OnboardingCandidatesResponse,
    OnboardingRecommendRequest,
    OnboardingRecommendationResponse,
    PipelineStatusResponse,
    SearchResponse,
    SimilarRecommendationResponse,
    StatusCounts,
    StatusResponse,
    UserRecommendationResponse,
)
from api.services.db_service import DatabaseUnavailable, get_onboarding_candidates, get_status, normalize_onboarding_domain, search_titles
from api.services.metrics_service import list_metric_runs, metric_notes
from api.services.pipeline_service import get_pipeline_status
from api.services.recommender_service import RecommenderUnavailable, recommend_for_onboarding, recommend_for_user, recommend_similar


ROOT = Path(__file__).resolve().parents[1]
ANIME_MODEL = ROOT / "models" / "model_weights" / "svd_anime.pkl"
MOVIE_MODEL = ROOT / "models" / "model_weights" / "svd_movie.pkl"

app = FastAPI(title="HybridRec API", version="mvp")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse()


@app.get("/status", response_model=StatusResponse)
def status() -> StatusResponse:
    model_files = ModelFilesStatus(svd_anime=ANIME_MODEL.exists(), svd_movie=MOVIE_MODEL.exists())
    try:
        current = get_status()
        return StatusResponse(
            db_reachable=True,
            counts=StatusCounts(**current["counts"]),
            dim_titles_with_description_vi_exists=bool(current["dim_titles_with_description_vi_exists"]),
            model_files=model_files,
            candidate_generation=CandidateGenerationStatus(experiment_only=True, promoted=False),
        )
    except Exception as exc:
        return StatusResponse(
            db_reachable=False,
            counts=StatusCounts(),
            dim_titles_with_description_vi_exists=False,
            model_files=model_files,
            candidate_generation=CandidateGenerationStatus(experiment_only=True, promoted=False),
            error=f"{type(exc).__name__}: {exc}",
        )


@app.get("/pipeline/status", response_model=PipelineStatusResponse)
def pipeline_status() -> PipelineStatusResponse:
    return PipelineStatusResponse(**get_pipeline_status())


@app.get("/search", response_model=SearchResponse)
def search(
    q: str = Query(..., min_length=1),
    limit: int = Query(20, ge=1, le=50),
    title_type: str | None = Query(None),
) -> SearchResponse:
    try:
        return SearchResponse(query=q, limit=limit, title_type=title_type, items=search_titles(q, limit, title_type))
    except DatabaseUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Search failed: {type(exc).__name__}") from exc


@app.get("/onboarding/candidates", response_model=OnboardingCandidatesResponse)
def onboarding_candidates(
    domain: str | None = Query("mixed"),
    limit: int = Query(10, ge=1, le=20),
) -> OnboardingCandidatesResponse:
    normalized_domain = normalize_onboarding_domain(domain)
    try:
        return OnboardingCandidatesResponse(
            domain=normalized_domain,
            limit=limit,
            items=get_onboarding_candidates(normalized_domain, limit),
        )
    except DatabaseUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Onboarding candidates failed: {type(exc).__name__}") from exc


@app.get("/recommend/user/{user_key}", response_model=UserRecommendationResponse)
def recommend_user(
    user_key: str,
    top_n: int = Query(10, ge=1, le=20),
) -> UserRecommendationResponse:
    try:
        items = recommend_for_user(user_key=user_key, top_n=top_n)
        return UserRecommendationResponse(user_key=user_key, top_n=top_n, items=items)
    except RecommenderUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/recommend/similar/{title_id}", response_model=SimilarRecommendationResponse)
def recommend_similar_titles(
    title_id: int,
    top_n: int = Query(10, ge=1, le=20),
) -> SimilarRecommendationResponse:
    try:
        items = recommend_similar(title_id=title_id, top_n=top_n)
        return SimilarRecommendationResponse(seed_title_id=title_id, top_n=top_n, items=items)
    except RecommenderUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/recommend/onboarding", response_model=OnboardingRecommendationResponse)
def recommend_onboarding(request: OnboardingRecommendRequest) -> OnboardingRecommendationResponse:
    normalized_domain = normalize_onboarding_domain(request.domain)
    try:
        result = recommend_for_onboarding(
            ratings=request.ratings,
            top_n=request.top_n,
            domain=normalized_domain,
        )
        return OnboardingRecommendationResponse(
            domain=normalized_domain,
            rated_count=len(request.ratings),
            positive_seed_count=int(result["positive_seed_count"]),
            top_n=request.top_n,
            items=result["items"],
        )
    except RecommenderUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.get("/metrics", response_model=MetricsResponse)
def metrics() -> MetricsResponse:
    try:
        return MetricsResponse(
            stable_recommender="domain_router",
            runs=list_metric_runs(),
            notes=metric_notes(),
            db_reachable=True,
        )
    except Exception as exc:
        return MetricsResponse(
            stable_recommender="domain_router",
            runs=[],
            notes=metric_notes(),
            db_reachable=False,
            error=f"{type(exc).__name__}: {exc}",
        )
