from __future__ import annotations

import argparse
import json
import os
import random
import time
from dataclasses import dataclass

import requests
from dotenv import load_dotenv
from sqlalchemy import create_engine, text


TMDB_BASE = "https://api.themoviedb.org/3"
JIKAN_BASE_DEFAULT = "https://api.jikan.moe/v4"
FALLBACK_GENRES = json.dumps(["Not available due to source API error"])
FALLBACK_SYNOPSIS = "Not available due to source API error"
JIKAN_HARD_FAIL_IDS = {"15407", "29643", "31667"}


@dataclass(frozen=True)
class PatchTarget:
    title_id: int
    source_id: str
    title_type: str
    needs_genres: bool
    needs_synopsis: bool


@dataclass(frozen=True)
class FetchResult:
    data: dict | None
    should_fallback: bool = False
    reason: str | None = None


@dataclass(frozen=True)
class MetadataResult:
    genres: str | None
    synopsis: str | None
    used_fallback: bool = False
    fallback_reason: str | None = None


def tmdb_headers() -> dict:
    token = os.getenv("TMDB_READ_ACCESS_TOKEN")
    if not token:
        raise EnvironmentError("TMDB_READ_ACCESS_TOKEN is not configured in .env")
    return {"accept": "application/json", "Authorization": f"Bearer {token}"}


def fetch_json(
    url: str,
    headers: dict | None = None,
    retries: int = 3,
    sleep_seconds: float = 2.0,
    request_timeout: int = 8,
) -> FetchResult:
    for attempt in range(1, retries + 1):
        try:
            response = requests.get(url, headers=headers, timeout=request_timeout)
            if response.status_code == 429:
                if attempt == retries:
                    print(f"[WARN] HTTP 429 for {url}; max retries reached", flush=True)
                    return FetchResult(None, should_fallback=True, reason="HTTP 429 max retries")
                wait = int(response.headers.get("Retry-After", max(2, int(sleep_seconds))))
                print(f"[WARN] HTTP 429 for {url}; retrying in {wait}s (attempt {attempt})", flush=True)
                time.sleep(wait)
                continue
            if response.status_code == 504:
                if attempt == retries:
                    print(f"[WARN] HTTP 504 for {url}; max retries reached", flush=True)
                    return FetchResult(None, should_fallback=True, reason="HTTP 504 max retries")
                wait = min(random.uniform(10, 15) * (2 ** (attempt - 1)), 60)
                print(f"[WARN] HTTP 504 for {url}; retrying in {wait:.1f}s (attempt {attempt})", flush=True)
                time.sleep(wait)
                continue
            if response.status_code == 404:
                time.sleep(sleep_seconds)
                return FetchResult(None)
            if response.status_code == 200:
                time.sleep(sleep_seconds)
                return FetchResult(response.json())
            print(f"[WARN] HTTP {response.status_code} for {url} (attempt {attempt})", flush=True)
        except requests.RequestException as exc:
            print(f"[WARN] Request failed for {url}: {exc} (attempt {attempt})", flush=True)
        time.sleep(min((2 ** attempt) + random.uniform(0, 1), 30))
    return FetchResult(None)


def fetch_metadata(
    target: PatchTarget,
    headers: dict,
    jikan_base: str,
    request_timeout: int,
) -> MetadataResult:
    if target.title_type == "MOVIE":
        result = fetch_json(
            f"{TMDB_BASE}/movie/{target.source_id}",
            headers=headers,
            request_timeout=request_timeout,
        )
        data = result.data
        if not data:
            return MetadataResult(None, None, result.should_fallback, result.reason)
        genres = [genre.get("id") for genre in data.get("genres", []) if genre.get("id") is not None]
        return MetadataResult(json.dumps(genres) if genres else None, data.get("overview") or None)

    if target.title_type == "TV_SHOW":
        result = fetch_json(
            f"{TMDB_BASE}/tv/{target.source_id}",
            headers=headers,
            request_timeout=request_timeout,
        )
        data = result.data
        if not data:
            return MetadataResult(None, None, result.should_fallback, result.reason)
        genres = [genre.get("id") for genre in data.get("genres", []) if genre.get("id") is not None]
        return MetadataResult(json.dumps(genres) if genres else None, data.get("overview") or None)

    if target.title_type == "ANIME":
        if target.source_id in JIKAN_HARD_FAIL_IDS:
            return MetadataResult(
                None,
                None,
                used_fallback=True,
                fallback_reason=f"known Jikan hard-fail ID {target.source_id}",
            )
        result = fetch_json(
            f"{jikan_base}/anime/{target.source_id}",
            request_timeout=request_timeout,
        )
        data = result.data
        payload = data.get("data") if data else None
        if not payload:
            return MetadataResult(None, None, result.should_fallback, result.reason)
        genres = [genre.get("name", "") for genre in payload.get("genres", []) if genre.get("name")]
        return MetadataResult(json.dumps(genres) if genres else None, payload.get("synopsis") or None)

    return MetadataResult(None, None)


def load_targets(conn, limit: int | None, title_type: str | None) -> list[PatchTarget]:
    sql = """
        SELECT title_id,
               source_id,
               title_type,
               (genres IS NULL OR jsonb_array_length(genres) = 0) AS needs_genres,
               (synopsis IS NULL OR btrim(synopsis) = '') AS needs_synopsis
        FROM dim_titles
        WHERE (
            genres IS NULL
            OR jsonb_array_length(genres) = 0
            OR synopsis IS NULL
            OR btrim(synopsis) = ''
        )
    """
    params = {}
    if title_type:
        sql += " AND title_type = :title_type"
        params["title_type"] = title_type
    sql += " ORDER BY title_id"
    if limit:
        sql += " LIMIT :limit"
        params["limit"] = limit

    rows = conn.execute(text(sql), params).mappings().all()
    return [
        PatchTarget(
            title_id=int(row["title_id"]),
            source_id=str(row["source_id"]),
            title_type=str(row["title_type"]),
            needs_genres=bool(row["needs_genres"]),
            needs_synopsis=bool(row["needs_synopsis"]),
        )
        for row in rows
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description="Patch missing dim_titles metadata")
    parser.add_argument("--limit", type=int, default=None, help="Maximum records to patch in this batch")
    parser.add_argument("--title-type", choices=["MOVIE", "TV_SHOW", "ANIME"], default=None)
    parser.add_argument("--request-timeout", type=int, default=8)
    parser.add_argument(
        "--fallback-only",
        action="store_true",
        help="Skip source APIs and apply fallback defaults to the selected batch",
    )
    args = parser.parse_args()
    if args.limit is not None and args.limit <= 0:
        raise SystemExit("[ERROR] --limit must be a positive integer")

    load_dotenv()
    db_url = os.getenv("POSTGRES_URL")
    if not db_url:
        raise SystemExit("[ERROR] POSTGRES_URL is not configured in .env")

    jikan_base = os.getenv("JIKAN_API_BASE_URL", JIKAN_BASE_DEFAULT)
    headers = tmdb_headers()
    engine = create_engine(db_url, pool_pre_ping=True)

    with engine.begin() as conn:
        total_genres = conn.execute(
            text("SELECT COUNT(*) FROM dim_titles WHERE genres IS NULL OR jsonb_array_length(genres) = 0")
        ).scalar()
        total_synopsis = conn.execute(
            text("SELECT COUNT(*) FROM dim_titles WHERE synopsis IS NULL OR btrim(synopsis) = ''")
        ).scalar()
        targets = load_targets(conn, args.limit, args.title_type)

    batch_label = f"batch limit {args.limit}" if args.limit else "all remaining targets"
    print(
        f"Loaded {len(targets)} patch targets ({batch_label}); "
        f"currently missing {total_genres} genres and {total_synopsis} synopsis",
        flush=True,
    )

    patched_genres = 0
    patched_synopsis = 0
    fallback_title_ids: list[int] = []

    for index, target in enumerate(targets, 1):
        print(
            f"Fetching {index}/{len(targets)}: "
            f"title_id={target.title_id}, source_id={target.source_id}, type={target.title_type}",
            flush=True,
        )
        if args.fallback_only:
            metadata = MetadataResult(
                None,
                None,
                used_fallback=True,
                fallback_reason="fallback-only batch mode",
            )
        else:
            metadata = fetch_metadata(target, headers, jikan_base, args.request_timeout)
        updates = {}
        used_fallback = metadata.used_fallback
        if target.needs_genres:
            if metadata.genres:
                updates["genres"] = metadata.genres
            else:
                updates["genres"] = FALLBACK_GENRES
                used_fallback = True
        if target.needs_synopsis:
            if metadata.synopsis:
                updates["synopsis"] = metadata.synopsis
            else:
                updates["synopsis"] = FALLBACK_SYNOPSIS
                used_fallback = True

        if used_fallback:
            fallback_title_ids.append(target.title_id)
            reason = metadata.fallback_reason or "source metadata unavailable"
            print(
                f"[WARN] Applying fallback for title_id={target.title_id}, "
                f"source_id={target.source_id}: {reason}",
                flush=True,
            )

        if updates:
            set_parts = []
            params = {"title_id": target.title_id}
            if "genres" in updates:
                set_parts.append("genres = CAST(:genres AS jsonb)")
                params["genres"] = updates["genres"]
            if "synopsis" in updates:
                set_parts.append("synopsis = :synopsis")
                params["synopsis"] = updates["synopsis"]

            with engine.begin() as conn:
                conn.execute(
                    text(f"UPDATE dim_titles SET {', '.join(set_parts)} WHERE title_id = :title_id"),
                    params,
                )
            patched_genres += int("genres" in updates)
            patched_synopsis += int("synopsis" in updates)

        if index % 10 == 0 or index == len(targets):
            print(
                f"Progress {index}/{len(targets)} - "
                f"Patched {patched_genres}/{total_genres} genres, "
                f"{patched_synopsis}/{total_synopsis} synopsis, "
                f"{len(fallback_title_ids)} fallback titles",
                flush=True,
            )

    print(
        f"Patched {patched_genres}/{total_genres} genres, "
        f"{patched_synopsis}/{total_synopsis} synopsis, "
        f"{len(fallback_title_ids)} fallback titles",
        flush=True,
    )
    if fallback_title_ids:
        print(f"Fallback title_ids: {', '.join(map(str, fallback_title_ids))}", flush=True)


if __name__ == "__main__":
    main()
