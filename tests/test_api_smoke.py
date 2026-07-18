from fastapi.testclient import TestClient
import pytest

from api.main import app
from api.services.display_utils import (
    dedupe_display_items,
    format_genres,
    format_reason,
    format_title_type,
    normalize_title_for_display,
)


client = TestClient(app)


def test_display_formatters():
    assert "Hoạt hình" in format_genres([16, 10759, 10765])
    assert "Hành động & Phiêu lưu" in format_genres([16, 10759, 10765])
    assert "Khoa học viễn tưởng & Giả tưởng" in format_genres("16, 10759, 10765")
    assert format_genres(["Drama", "Romance"]) == "Chính kịch, Lãng mạn"
    assert format_title_type("TV_SHOW") == "Phim bộ / TV Series"
    assert format_title_type("ANIME") == "Anime"
    assert format_title_type("MOVIE") == "Phim"
    assert "Gợi ý dựa trên 7 nội dung" in format_reason("cold_start_content_profile;based_on=7_rated_titles")


def test_display_dedupe_helpers_do_not_crash():
    assert normalize_title_for_display("The Frieren: Beyond Journey's End!") == "frieren beyond journey s end"
    items = [
        {"title_id": 1, "title": "Example Title", "title_type": "TV_SHOW", "popularity_score": 1},
        {"title_id": 2, "title": "Example Title", "title_type": "ANIME", "popularity_score": 2},
        {"title_id": 3, "title": "Example Title Movie", "title_type": "MOVIE", "popularity_score": 3},
    ]
    deduped = dedupe_display_items(items)
    assert [item["title_id"] for item in deduped] == [2, 3]


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "hybridrec-api"
    assert payload["version"] == "mvp"


def test_status_endpoint_does_not_crash():
    response = client.get("/status")
    assert response.status_code == 200
    payload = response.json()
    assert "db_reachable" in payload
    assert "counts" in payload
    assert "candidate_generation" in payload
    assert payload["candidate_generation"]["experiment_only"] is True
    assert payload["candidate_generation"]["promoted"] is False


def test_pipeline_status_endpoint_does_not_crash():
    response = client.get("/pipeline/status")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] in {"never_run", "running", "success", "failed", "unreadable", "unknown"}
    assert "schedule" in payload
    assert "stages" in payload


def test_metrics_endpoint_does_not_crash():
    response = client.get("/metrics")
    assert response.status_code == 200
    payload = response.json()
    assert payload["stable_recommender"] == "domain_router"
    assert "runs" in payload
    assert "notes" in payload


def test_onboarding_candidates_endpoint_if_db_reachable():
    status_response = client.get("/status")
    assert status_response.status_code == 200
    if not status_response.json().get("db_reachable"):
        pytest.skip("Database is not reachable in this environment")

    response = client.get("/onboarding/candidates?domain=mixed&limit=5")
    assert response.status_code == 200
    payload = response.json()
    assert payload["domain"] == "mixed"
    assert payload["limit"] == 5
    assert "items" in payload
    assert all(item.get("title_type") != "TV_SHOW" for item in payload["items"])
    assert all(item.get("title_type_label") != "TV_SHOW" for item in payload["items"])


def test_onboarding_recommendation_endpoint_if_db_and_model_reachable():
    status_response = client.get("/status")
    assert status_response.status_code == 200
    status_payload = status_response.json()
    if not status_payload.get("db_reachable"):
        pytest.skip("Database is not reachable in this environment")

    candidates_response = client.get("/onboarding/candidates?domain=mixed&limit=5")
    assert candidates_response.status_code == 200
    candidates = candidates_response.json().get("items", [])
    if len(candidates) < 1:
        pytest.skip("No onboarding candidates available")

    ratings = [
        {"title_id": item["title_id"], "rating": 8}
        for item in candidates[:5]
    ]
    response = client.post(
        "/recommend/onboarding",
        json={"domain": "mixed", "top_n": 5, "ratings": ratings},
    )
    if response.status_code == 503:
        pytest.skip(response.json().get("detail", "Recommender unavailable"))
    assert response.status_code == 200
    payload = response.json()
    assert payload["recommender"] == "cold_start_content_profile"
    assert payload["rated_count"] == len(ratings)
    assert "items" in payload
