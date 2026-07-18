from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

from api.services.db_service import (
    get_onboarding_candidates,
    get_titles_by_id,
    get_titles_by_ids,
    normalize_onboarding_domain,
)
from api.services.display_utils import format_reason, format_score, format_title_type


ROOT = Path(__file__).resolve().parents[2]
MODELS_DIR = ROOT / "models"


class RecommenderUnavailable(RuntimeError):
    pass


@lru_cache(maxsize=1)
def get_recommender():
    if str(MODELS_DIR) not in sys.path:
        sys.path.insert(0, str(MODELS_DIR))
    try:
        from domain_router_recommender import DomainRouterRecommender

        return DomainRouterRecommender.build()
    except Exception as exc:
        raise RecommenderUnavailable(f"Failed to load domain router: {type(exc).__name__}: {exc}") from exc


@lru_cache(maxsize=1)
def get_content_engine():
    if str(MODELS_DIR) not in sys.path:
        sys.path.insert(0, str(MODELS_DIR))
    try:
        from content_engine import ContentEngine

        return ContentEngine.build()
    except Exception as exc:
        raise RecommenderUnavailable(f"Failed to load content engine: {type(exc).__name__}: {exc}") from exc


def _normalize_items(rows: list[dict[str, Any]], reason_fallback: str) -> list[dict[str, Any]]:
    title_ids = [int(row["title_id"]) for row in rows if row.get("title_id") is not None]
    metadata = get_titles_by_id(title_ids)
    items: list[dict[str, Any]] = []
    for row in rows:
        title_id = int(row["title_id"])
        details = metadata.get(title_id, {})
        raw_reason = row.get("explanation") or row.get("score_source") or reason_fallback
        score = None if row.get("score") is None else float(row["score"])
        items.append(
            {
                "title_id": title_id,
                "title": details.get("title") or row.get("primary_title") or "",
                "title_type": details.get("title_type") or row.get("title_type"),
                "title_type_label": details.get("title_type_label")
                or format_title_type(details.get("title_type") or row.get("title_type")),
                "score": score,
                "score_label": format_score(score),
                "genres": details.get("genres"),
                "genres_label": details.get("genres_label") or details.get("genres"),
                "description_vi": details.get("description_vi"),
                "poster_url": details.get("poster_url"),
                "reason": raw_reason,
                "reason_label": format_reason(raw_reason),
            }
        )
    return items


def recommend_for_user(user_key: str, top_n: int) -> list[dict[str, Any]]:
    try:
        router = get_recommender()
        rows = router.recommend_for_user(user_key=user_key, top_n=top_n)
        return _normalize_items(rows, reason_fallback="domain_router")
    except RecommenderUnavailable:
        raise
    except Exception as exc:
        raise RecommenderUnavailable(f"Recommendation failed: {type(exc).__name__}: {exc}") from exc


def recommend_similar(title_id: int, top_n: int) -> list[dict[str, Any]]:
    try:
        router = get_recommender()
        rows = router.recommend_similar(seed_title_id=title_id, top_n=top_n)
        return _normalize_items(rows, reason_fallback="content_engine")
    except RecommenderUnavailable:
        raise
    except Exception as exc:
        raise RecommenderUnavailable(f"Similar-title recommendation failed: {type(exc).__name__}: {exc}") from exc


def _rating_value(item: Any) -> float:
    if isinstance(item, dict):
        return float(item.get("rating", 0.0))
    return float(getattr(item, "rating", 0.0))


def _title_id_value(item: Any) -> int:
    if isinstance(item, dict):
        return int(item["title_id"])
    return int(getattr(item, "title_id"))


def _normalise_rating_weight(rating: float) -> float:
    return max(0.0, min(1.0, (float(rating) - 1.0) / 9.0))


def _domain_allows(title_type: str | None, domain: str) -> bool:
    if domain == "anime":
        return title_type == "ANIME"
    if domain == "movie":
        return title_type == "MOVIE"
    return title_type in {"ANIME", "MOVIE"}


def recommend_for_onboarding(
    ratings: list[Any],
    top_n: int = 10,
    domain: str | None = None,
) -> dict[str, Any]:
    if not ratings:
        raise RecommenderUnavailable("At least one onboarding rating is required")

    normalized_domain = normalize_onboarding_domain(domain)
    bounded_top_n = max(1, min(int(top_n), 20))
    parsed = [
        {"title_id": _title_id_value(item), "rating": _rating_value(item)}
        for item in ratings
    ]
    rated_ids = {item["title_id"] for item in parsed}
    positive = [item for item in parsed if item["rating"] >= 6.0]
    if not positive:
        positive = [max(parsed, key=lambda item: item["rating"])]

    content_engine = get_content_engine()
    score_by_title_id: dict[int, float] = {}
    for seed in positive:
        seed_id = int(seed["title_id"])
        weight = max(_normalise_rating_weight(float(seed["rating"])), 0.1)
        try:
            similar_rows = content_engine.get_similar_titles(seed_id, top_n=100)
        except ValueError:
            continue
        for row in similar_rows:
            candidate_id = int(row["title_id"])
            if candidate_id in rated_ids:
                continue
            if not _domain_allows(row.get("title_type"), normalized_domain):
                continue
            score_by_title_id[candidate_id] = score_by_title_id.get(candidate_id, 0.0) + (
                float(row.get("content_score") or 0.0) * weight
            )

    max_content_score = max(score_by_title_id.values(), default=0.0)
    candidate_ids = list(score_by_title_id)
    metadata = get_titles_by_ids(candidate_ids) if candidate_ids else {}
    max_popularity = max(
        (float(item["popularity_score"]) for item in metadata.values() if item.get("popularity_score") is not None),
        default=0.0,
    )

    results: list[dict[str, Any]] = []
    for title_id, raw_content_score in score_by_title_id.items():
        details = metadata.get(title_id)
        if not details:
            continue
        if not _domain_allows(details.get("title_type"), normalized_domain):
            continue
        content_score = raw_content_score / max_content_score if max_content_score > 0 else 0.0
        popularity = float(details.get("popularity_score") or 0.0)
        popularity_norm = popularity / max_popularity if max_popularity > 0 else 0.0
        final_score = 0.85 * content_score + 0.15 * popularity_norm
        results.append(
            {
                "title_id": title_id,
                "primary_title": details.get("title"),
                "title_type": details.get("title_type"),
                "score": final_score,
                "explanation": (
                    "cold_start_content_profile; "
                    f"based_on={len(positive)}_rated_titles"
                ),
            }
        )

    if not results:
        fallback_rows = get_onboarding_candidates(normalized_domain, limit=max(bounded_top_n * 3, 20))
        max_popularity = max(
            (float(row["popularity_score"]) for row in fallback_rows if row.get("popularity_score") is not None),
            default=0.0,
        )
        for row in fallback_rows:
            title_id = int(row["title_id"])
            if title_id in rated_ids:
                continue
            popularity = float(row.get("popularity_score") or 0.0)
            score = popularity / max_popularity if max_popularity > 0 else 0.0
            results.append(
                {
                    "title_id": title_id,
                    "primary_title": row.get("title"),
                    "title_type": row.get("title_type"),
                    "score": score,
                    "explanation": (
                        "cold_start_content_profile; popularity_fallback; "
                        f"based_on={len(positive)}_rated_titles"
                    ),
                }
            )

    results.sort(key=lambda item: float(item.get("score") or 0.0), reverse=True)
    return {
        "items": _normalize_items(results[:bounded_top_n], reason_fallback="cold_start_content_profile"),
        "positive_seed_count": len(positive),
    }
