from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from api.services.display_utils import format_genres, format_title_type


ROOT = Path(__file__).resolve().parents[2]
TITLE_VIEW = "dim_titles_with_description_vi"


class DatabaseUnavailable(RuntimeError):
    pass


def get_database_url() -> str:
    load_dotenv(ROOT / ".env")
    db_url = os.getenv("POSTGRES_URL")
    if not db_url:
        raise DatabaseUnavailable("POSTGRES_URL is not configured")
    return db_url


def create_db_engine() -> Engine:
    return create_engine(get_database_url(), pool_pre_ping=True)


def parse_genres(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, (list, dict)):
        return value
    try:
        return json.loads(value)
    except (TypeError, json.JSONDecodeError):
        return value


def row_to_title_item(row: dict[str, Any]) -> dict[str, Any]:
    title_type = row.get("title_type")
    genres_label = format_genres(row.get("genres"))
    return {
        "title_id": int(row["title_id"]),
        "title": row.get("primary_title") or row.get("title") or "",
        "title_type": title_type,
        "title_type_label": format_title_type(title_type),
        "genres": genres_label,
        "genres_label": genres_label,
        "synopsis": row.get("synopsis"),
        "description_vi": row.get("description_vi"),
        "poster_url": row.get("poster_url"),
        "popularity_score": None if row.get("popularity_score") is None else float(row["popularity_score"]),
    }


def object_exists(engine: Engine, object_name: str) -> bool:
    with engine.connect() as conn:
        return bool(
            conn.execute(
                text("SELECT to_regclass(:object_name) IS NOT NULL"),
                {"object_name": f"public.{object_name}"},
            ).scalar()
        )


def get_status() -> dict[str, Any]:
    engine = create_db_engine()
    with engine.connect() as conn:
        counts = {
            "dim_titles": int(conn.execute(text("SELECT COUNT(*) FROM dim_titles")).scalar() or 0),
            "fact_ratings": int(conn.execute(text("SELECT COUNT(*) FROM fact_ratings")).scalar() or 0),
            "title_descriptions_vi": 0,
            "evaluation_runs": 0,
        }
        title_descriptions_exists = bool(
            conn.execute(text("SELECT to_regclass('public.title_descriptions_vi') IS NOT NULL")).scalar()
        )
        evaluation_runs_exists = bool(
            conn.execute(text("SELECT to_regclass('public.evaluation_runs') IS NOT NULL")).scalar()
        )
        view_exists = bool(
            conn.execute(text("SELECT to_regclass('public.dim_titles_with_description_vi') IS NOT NULL")).scalar()
        )
        if title_descriptions_exists:
            counts["title_descriptions_vi"] = int(
                conn.execute(text("SELECT COUNT(*) FROM title_descriptions_vi")).scalar() or 0
            )
        if evaluation_runs_exists:
            counts["evaluation_runs"] = int(conn.execute(text("SELECT COUNT(*) FROM evaluation_runs")).scalar() or 0)
    return {
        "db_reachable": True,
        "counts": counts,
        "dim_titles_with_description_vi_exists": view_exists,
    }


def normalize_title_type_filter(title_type: str | None) -> str | None:
    if not title_type:
        return None
    normalized = str(title_type).strip().upper()
    return normalized if normalized in {"ANIME", "MOVIE", "TV_SHOW"} else None


def search_titles(query: str, limit: int, title_type: str | None = None) -> list[dict[str, Any]]:
    engine = create_db_engine()
    view_exists = object_exists(engine, TITLE_VIEW)
    source = TITLE_VIEW if view_exists else "dim_titles"
    description_column = "description_vi" if view_exists else "NULL AS description_vi"
    normalized_type = normalize_title_type_filter(title_type)
    type_clause = "AND title_type = :title_type" if normalized_type else ""
    sql = text(
        f"""
        SELECT title_id,
               primary_title,
               title_type,
               genres::text AS genres,
               synopsis,
               {description_column},
               poster_url,
               popularity_score
        FROM {source}
        WHERE primary_title ILIKE :pattern
          {type_clause}
        ORDER BY popularity_score DESC NULLS LAST, primary_title
        LIMIT :limit
        """
    )
    with engine.connect() as conn:
        params: dict[str, Any] = {"pattern": f"%{query}%", "limit": int(limit)}
        if normalized_type:
            params["title_type"] = normalized_type
        rows = conn.execute(sql, params).mappings().all()
    return [row_to_title_item(dict(row)) for row in rows]


def get_titles_by_id(title_ids: list[int]) -> dict[int, dict[str, Any]]:
    if not title_ids:
        return {}
    engine = create_db_engine()
    view_exists = object_exists(engine, TITLE_VIEW)
    source = TITLE_VIEW if view_exists else "dim_titles"
    description_column = "description_vi" if view_exists else "NULL AS description_vi"
    sql = text(
        f"""
        SELECT title_id,
               primary_title,
               title_type,
               genres::text AS genres,
               synopsis,
               {description_column},
               poster_url,
               popularity_score
        FROM {source}
        WHERE title_id = ANY(:title_ids)
        """
    )
    with engine.connect() as conn:
        rows = conn.execute(sql, {"title_ids": [int(title_id) for title_id in title_ids]}).mappings().all()
    return {int(row["title_id"]): row_to_title_item(dict(row)) for row in rows}


def get_titles_by_ids(title_ids: list[int]) -> dict[int, dict[str, Any]]:
    return get_titles_by_id(title_ids)


def normalize_onboarding_domain(domain: str | None) -> str:
    normalized = (domain or "mixed").strip().lower()
    if normalized in {"anime", "movie", "mixed"}:
        return normalized
    if normalized in {"movies", "movie/tv", "tv"}:
        return "movie"
    return "mixed"


def get_onboarding_candidates(domain: str | None = None, limit: int = 10) -> list[dict[str, Any]]:
    normalized_domain = normalize_onboarding_domain(domain)
    bounded_limit = max(1, min(int(limit), 50))
    engine = create_db_engine()
    view_exists = object_exists(engine, TITLE_VIEW)
    source = TITLE_VIEW if view_exists else "dim_titles"
    description_column = "description_vi" if view_exists else "NULL AS description_vi"
    domain_clause = ""
    params: dict[str, Any] = {"pool_limit": max(bounded_limit * 12, 60), "limit": bounded_limit}
    if normalized_domain == "mixed":
        anime_limit = (bounded_limit + 1) // 2
        movie_limit = bounded_limit - anime_limit
        sql = text(
            f"""
            WITH anime_pool AS (
                SELECT title_id,
                       primary_title,
                       title_type,
                       genres::text AS genres,
                       synopsis,
                       {description_column},
                       poster_url,
                       popularity_score
                FROM {source}
                WHERE primary_title IS NOT NULL
                  AND btrim(primary_title) <> ''
                  AND synopsis IS NOT NULL
                  AND btrim(synopsis) <> ''
                  AND title_type = 'ANIME'
                ORDER BY
                  CASE WHEN poster_url IS NULL OR btrim(poster_url) = '' THEN 1 ELSE 0 END,
                  popularity_score DESC NULLS LAST,
                  title_id
                LIMIT :pool_limit
            ),
            movie_pool AS (
                SELECT title_id,
                       primary_title,
                       title_type,
                       genres::text AS genres,
                       synopsis,
                       {description_column},
                       poster_url,
                       popularity_score
                FROM {source}
                WHERE primary_title IS NOT NULL
                  AND btrim(primary_title) <> ''
                  AND synopsis IS NOT NULL
                  AND btrim(synopsis) <> ''
                  AND title_type = 'MOVIE'
                ORDER BY
                  CASE WHEN poster_url IS NULL OR btrim(poster_url) = '' THEN 1 ELSE 0 END,
                  popularity_score DESC NULLS LAST,
                  title_id
                LIMIT :pool_limit
            ),
            picked AS (
                SELECT * FROM (SELECT * FROM anime_pool ORDER BY random() LIMIT :anime_limit) anime_pick
                UNION ALL
                SELECT * FROM (SELECT * FROM movie_pool ORDER BY random() LIMIT :movie_limit) movie_pick
            )
            SELECT *
            FROM picked
            ORDER BY random()
            LIMIT :limit
            """
        )
        with engine.connect() as conn:
            rows = conn.execute(
                sql,
                {
                    "pool_limit": max(bounded_limit * 12, 60),
                    "anime_limit": anime_limit,
                    "movie_limit": movie_limit,
                    "limit": bounded_limit,
                },
            ).mappings().all()
        return [row_to_title_item(dict(row)) for row in rows]

    if normalized_domain == "anime":
        domain_clause = "AND title_type = 'ANIME'"
    elif normalized_domain == "movie":
        domain_clause = "AND title_type = 'MOVIE'"
    else:
        domain_clause = "AND title_type IN ('ANIME', 'MOVIE')"

    sql = text(
        f"""
        WITH popular AS (
            SELECT title_id,
                   primary_title,
                   title_type,
                   genres::text AS genres,
                   synopsis,
                   {description_column},
                   poster_url,
                   popularity_score
            FROM {source}
            WHERE primary_title IS NOT NULL
              AND btrim(primary_title) <> ''
              AND synopsis IS NOT NULL
              AND btrim(synopsis) <> ''
              {domain_clause}
            ORDER BY
              CASE WHEN poster_url IS NULL OR btrim(poster_url) = '' THEN 1 ELSE 0 END,
              popularity_score DESC NULLS LAST,
              title_id
            LIMIT :pool_limit
        )
        SELECT *
        FROM popular
        ORDER BY random()
        LIMIT :limit
        """
    )
    with engine.connect() as conn:
        rows = conn.execute(sql, params).mappings().all()
    return [row_to_title_item(dict(row)) for row in rows]
