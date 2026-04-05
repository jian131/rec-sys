"""
etl/transform_load.py
---------------------
Nhận raw data từ extract scripts, normalize về dim_titles schema,
rồi upsert vào PostgreSQL bằng INSERT ... ON CONFLICT DO UPDATE.
"""

import json
from datetime import date
from typing import Literal

from sqlalchemy import text
from sqlalchemy.engine import Engine

POSTER_BASE = "https://image.tmdb.org/t/p/w500"

TitleType = Literal["MOVIE", "TV_SHOW", "ANIME"]


# ─── Normalize ───────────────────────────────────────────────────────────────

def _safe_date(value: str | None) -> date | None:
    """Parse YYYY-MM-DD string thành date object, trả None nếu lỗi."""
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except (ValueError, TypeError):
        return None


def normalize_tmdb_movie(raw: dict) -> dict:
    genre_ids = raw.get("genre_ids", [])
    return {
        "source_id":       str(raw["id"]),
        "title_type":      "MOVIE",
        "primary_title":   raw.get("title") or raw.get("original_title", ""),
        "genres":          json.dumps(genre_ids),
        "synopsis":        raw.get("overview") or None,
        "release_date":    _safe_date(raw.get("release_date")),
        "popularity_score": raw.get("vote_average"),
        "poster_url":      f"{POSTER_BASE}{raw['poster_path']}" if raw.get("poster_path") else None,
    }


def normalize_tmdb_tv(raw: dict) -> dict:
    genre_ids = raw.get("genre_ids", [])
    return {
        "source_id":       str(raw["id"]),
        "title_type":      "TV_SHOW",
        "primary_title":   raw.get("name") or raw.get("original_name", ""),
        "genres":          json.dumps(genre_ids),
        "synopsis":        raw.get("overview") or None,
        "release_date":    _safe_date(raw.get("first_air_date")),
        "popularity_score": raw.get("vote_average"),
        "poster_url":      f"{POSTER_BASE}{raw['poster_path']}" if raw.get("poster_path") else None,
    }


def normalize_jikan_anime(raw: dict) -> dict:
    genres = [g.get("name", "") for g in raw.get("genres", [])]
    aired_from = raw.get("aired", {}).get("from")
    image_url = (
        raw.get("images", {}).get("jpg", {}).get("large_image_url")
        or raw.get("images", {}).get("jpg", {}).get("image_url")
    )
    return {
        "source_id":       str(raw["mal_id"]),
        "title_type":      "ANIME",
        "primary_title":   raw.get("title") or raw.get("title_english") or "",
        "genres":          json.dumps(genres),
        "synopsis":        raw.get("synopsis") or None,
        "release_date":    _safe_date(aired_from),
        "popularity_score": raw.get("score"),
        "poster_url":      image_url,
    }


# ─── Load ────────────────────────────────────────────────────────────────────

_UPSERT_SQL = text("""
    INSERT INTO dim_titles
        (source_id, title_type, primary_title, genres,
         synopsis, release_date, popularity_score, poster_url)
    VALUES
        (:source_id, :title_type, :primary_title, CAST(:genres AS jsonb),
         :synopsis, :release_date, :popularity_score, :poster_url)
    ON CONFLICT (source_id, title_type) DO UPDATE SET
        primary_title    = EXCLUDED.primary_title,
        genres           = EXCLUDED.genres,
        synopsis         = EXCLUDED.synopsis,
        release_date     = EXCLUDED.release_date,
        popularity_score = EXCLUDED.popularity_score,
        poster_url       = EXCLUDED.poster_url
""")


def transform_and_load(
    engine: Engine,
    raw_data: list[dict],
    title_type: TitleType,
) -> dict:
    """
    Transform raw data và load vào dim_titles.
    Trả về {"fetched": N, "transformed": M, "loaded": Z}.
    """
    fetched = len(raw_data)

    # Transform
    normalizers = {
        "MOVIE":   normalize_tmdb_movie,
        "TV_SHOW": normalize_tmdb_tv,
        "ANIME":   normalize_jikan_anime,
    }
    normalize = normalizers[title_type]

    rows = []
    for raw in raw_data:
        try:
            rows.append(normalize(raw))
        except (KeyError, TypeError):
            pass  # Bỏ qua record thiếu field bắt buộc

    transformed = len(rows)

    # Load trong một transaction
    loaded = 0
    with engine.begin() as conn:
        for row in rows:
            conn.execute(_UPSERT_SQL, row)
            loaded += 1

    print(f"  [{title_type}] Fetched {fetched} | Transformed {transformed} | Loaded {loaded} records")
    return {"fetched": fetched, "transformed": transformed, "loaded": loaded}
