from __future__ import annotations

import argparse
import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ML25M_DIR = ROOT / "data" / "raw" / "ml-25m"
DEFAULT_REPORTS_DIR = ROOT / "reports"
DEFAULT_REPORT = DEFAULT_REPORTS_DIR / "ml25m_mapping_report.json"
DEFAULT_MATCHED = DEFAULT_REPORTS_DIR / "ml25m_mapping_matched.csv"
DEFAULT_UNMATCHED_WAREHOUSE = DEFAULT_REPORTS_DIR / "ml25m_mapping_unmatched_warehouse_movies.csv"

WAREHOUSE_MOVIES_SQL = text(
    """
    SELECT title_id, source_id, primary_title
    FROM dim_titles
    WHERE title_type = 'MOVIE'
    """
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_external_id(value) -> str | None:
    if pd.isna(value):
        return None
    raw = str(value).strip()
    if not raw or raw.lower() in {"nan", "none", "null", "<na>"}:
        return None
    try:
        numeric = float(raw)
    except ValueError:
        return raw
    return str(int(numeric)) if numeric.is_integer() else raw


def require_file(path: Path) -> None:
    if not path.exists():
        raise SystemExit(f"[ERROR] Required file not found: {path}")


def require_columns(frame: pd.DataFrame, name: str, columns: set[str]) -> None:
    missing = columns - set(frame.columns)
    if missing:
        raise SystemExit(f"[ERROR] {name} missing required columns: {sorted(missing)}")


def read_ml25m_catalog(ml25m_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame, Path]:
    links_path = ml25m_dir / "links.csv"
    movies_path = ml25m_dir / "movies.csv"
    ratings_path = ml25m_dir / "ratings.csv"
    for path in (links_path, movies_path, ratings_path):
        require_file(path)

    links = pd.read_csv(
        links_path,
        dtype={"movieId": "string", "imdbId": "string", "tmdbId": "string"},
        keep_default_na=False,
    )
    movies = pd.read_csv(
        movies_path,
        dtype={"movieId": "string", "title": "string", "genres": "string"},
        keep_default_na=False,
    )
    require_columns(links, "links.csv", {"movieId", "imdbId", "tmdbId"})
    require_columns(movies, "movies.csv", {"movieId", "title", "genres"})

    for frame_name, frame in (("links.csv", links), ("movies.csv", movies)):
        frame["movieId"] = pd.to_numeric(frame["movieId"], errors="coerce")
        if frame["movieId"].isna().any():
            raise SystemExit(f"[ERROR] {frame_name} has invalid movieId values")
        frame["movieId"] = frame["movieId"].astype("int64")

    links["tmdb_id_norm"] = links["tmdbId"].map(normalize_external_id)
    return links, movies, ratings_path


def load_warehouse_movies() -> pd.DataFrame:
    load_dotenv(ROOT / ".env")
    db_url = os.getenv("POSTGRES_URL")
    if not db_url:
        raise SystemExit("[ERROR] POSTGRES_URL is not configured in .env")

    engine = create_engine(db_url, pool_pre_ping=True)
    with engine.connect() as conn:
        transaction = conn.begin()
        try:
            conn.execute(text("SET TRANSACTION READ ONLY"))
            warehouse = pd.read_sql_query(WAREHOUSE_MOVIES_SQL, conn)
        finally:
            transaction.rollback()

    require_columns(warehouse, "dim_titles MOVIE query", {"title_id", "source_id", "primary_title"})
    warehouse["source_id_norm"] = warehouse["source_id"].map(normalize_external_id)
    return warehouse


def build_mapping(
    links: pd.DataFrame,
    movies: pd.DataFrame,
    warehouse: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    catalog = movies.merge(
        links[["movieId", "imdbId", "tmdbId", "tmdb_id_norm"]],
        on="movieId",
        how="left",
    )
    catalog = catalog.rename(columns={"title": "movielens_title", "genres": "movielens_genres"})

    matched = catalog.merge(
        warehouse[["title_id", "source_id", "primary_title", "source_id_norm"]],
        left_on="tmdb_id_norm",
        right_on="source_id_norm",
        how="inner",
    )
    matched = matched.rename(columns={"primary_title": "warehouse_title"})
    matched["title_id"] = matched["title_id"].astype("int64")
    matched_ids = set(matched["title_id"].astype("int64"))
    unmatched_warehouse = warehouse.loc[~warehouse["title_id"].astype("int64").isin(matched_ids)].copy()

    return catalog, matched, unmatched_warehouse


def audit_ratings(
    ratings_path: Path,
    movie_to_title: dict[int, int],
    chunksize: int,
) -> tuple[dict, pd.DataFrame]:
    matched_movie_ids = set(movie_to_title)
    scanned = 0
    mappable = 0
    users: set[int] = set()
    rated_movies: set[int] = set()
    ratings_per_movie: Counter[int] = Counter()
    rating_min = None
    rating_max = None
    rating_sum = 0.0

    chunks = pd.read_csv(
        ratings_path,
        usecols=["userId", "movieId", "rating"],
        dtype={"userId": "int64", "movieId": "int64", "rating": "float64"},
        chunksize=chunksize,
    )
    for chunk in chunks:
        scanned += int(len(chunk))
        filtered = chunk.loc[chunk["movieId"].isin(matched_movie_ids)]
        if filtered.empty:
            continue

        count = int(len(filtered))
        mappable += count
        users.update(int(value) for value in filtered["userId"].unique())
        rated_movies.update(int(value) for value in filtered["movieId"].unique())
        ratings_per_movie.update(int(value) for value in filtered["movieId"])
        current_min = float(filtered["rating"].min())
        current_max = float(filtered["rating"].max())
        rating_min = current_min if rating_min is None else min(rating_min, current_min)
        rating_max = current_max if rating_max is None else max(rating_max, current_max)
        rating_sum += float(filtered["rating"].sum())

    per_movie_rows = [
        {
            "movieId": movie_id,
            "title_id": movie_to_title[movie_id],
            "rating_count": count,
        }
        for movie_id, count in ratings_per_movie.items()
    ]
    per_movie = pd.DataFrame(per_movie_rows)
    if per_movie.empty:
        stats = {"min": 0, "avg": 0.0, "max": 0}
    else:
        stats = {
            "min": int(per_movie["rating_count"].min()),
            "avg": round(float(per_movie["rating_count"].mean()), 4),
            "max": int(per_movie["rating_count"].max()),
        }

    rating_value_stats = {
        "min": rating_min,
        "avg": round(rating_sum / mappable, 6) if mappable else None,
        "max": rating_max,
    }
    counts = {
        "scanned_ratings_rows": scanned,
        "mappable_ratings_rows": mappable,
        "distinct_users_in_mappable_ratings": len(users),
        "distinct_rated_movies_mappable": len(rated_movies),
        "ratings_per_matched_movie_count_stats": stats,
        "rating_value_stats_raw_0_5_to_5": rating_value_stats,
    }
    return counts, per_movie


def safe_rate(numerator: int, denominator: int) -> float:
    return round(numerator / denominator, 6) if denominator else 0.0


def top_bottom_movies(per_movie: pd.DataFrame, matched: pd.DataFrame) -> tuple[list[dict], list[dict]]:
    if per_movie.empty:
        return [], []
    info = matched[
        ["movieId", "tmdbId", "imdbId", "movielens_title", "title_id", "warehouse_title", "source_id"]
    ].drop_duplicates("movieId")
    enriched = per_movie.merge(info, on=["movieId", "title_id"], how="left")
    columns = [
        "movieId",
        "title_id",
        "tmdbId",
        "imdbId",
        "movielens_title",
        "warehouse_title",
        "source_id",
        "rating_count",
    ]
    top = enriched.sort_values(["rating_count", "movieId"], ascending=[False, True]).head(20)
    bottom = enriched.sort_values(["rating_count", "movieId"], ascending=[True, True]).head(20)
    return top[columns].to_dict("records"), bottom[columns].to_dict("records")


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit ML-25M mapping to existing warehouse movies")
    parser.add_argument("--ml25m-dir", type=Path, default=DEFAULT_ML25M_DIR)
    parser.add_argument("--chunksize", type=int, default=1_000_000)
    parser.add_argument("--report-out", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--matched-out", type=Path, default=DEFAULT_MATCHED)
    parser.add_argument("--unmatched-warehouse-out", type=Path, default=DEFAULT_UNMATCHED_WAREHOUSE)
    args = parser.parse_args()

    if args.chunksize <= 0:
        raise SystemExit("[ERROR] --chunksize must be positive")

    links, movies, ratings_path = read_ml25m_catalog(args.ml25m_dir)
    warehouse = load_warehouse_movies()
    catalog, matched, unmatched_warehouse = build_mapping(links, movies, warehouse)
    movie_to_title = {
        int(row.movieId): int(row.title_id)
        for row in matched[["movieId", "title_id"]].drop_duplicates().itertuples(index=False)
    }
    rating_counts, per_movie = audit_ratings(ratings_path, movie_to_title, args.chunksize)
    top20, bottom20 = top_bottom_movies(per_movie, matched)

    counts = {
        "warehouse_movie_rows": int(len(warehouse)),
        "ml25m_movies_rows": int(len(movies)),
        "ml25m_links_rows": int(len(links)),
        "ml25m_links_rows_with_tmdb_id": int(links["tmdb_id_norm"].notna().sum()),
        "matched_warehouse_movies_via_tmdb_id": int(matched["title_id"].nunique()),
        "matched_ml25m_movies_via_tmdb_id": int(matched["movieId"].nunique()),
        **rating_counts,
    }
    rates = {
        "match_rate_on_warehouse_movie_rows": safe_rate(
            counts["matched_warehouse_movies_via_tmdb_id"],
            counts["warehouse_movie_rows"],
        ),
        "match_rate_on_ml25m_links_with_tmdb_id": safe_rate(
            counts["matched_ml25m_movies_via_tmdb_id"],
            counts["ml25m_links_rows_with_tmdb_id"],
        ),
        "mappable_rating_rate_over_scanned": safe_rate(
            counts["mappable_ratings_rows"],
            counts["scanned_ratings_rows"],
        ),
    }

    matched_columns = [
        "movieId",
        "tmdbId",
        "imdbId",
        "movielens_title",
        "movielens_genres",
        "title_id",
        "warehouse_title",
        "source_id",
    ]
    unmatched_columns = ["title_id", "source_id", "primary_title"]
    args.report_out.parent.mkdir(parents=True, exist_ok=True)
    args.matched_out.parent.mkdir(parents=True, exist_ok=True)
    args.unmatched_warehouse_out.parent.mkdir(parents=True, exist_ok=True)
    matched[matched_columns].sort_values(["title_id", "movieId"]).to_csv(
        args.matched_out,
        index=False,
        encoding="utf-8",
    )
    unmatched_warehouse[unmatched_columns].sort_values("title_id").to_csv(
        args.unmatched_warehouse_out,
        index=False,
        encoding="utf-8",
    )

    report = {
        "generated_at": utc_now(),
        "mode": "read_only_audit_no_db_writes_no_schema_changes_no_catalog_import",
        "inputs": {
            "links_csv": str(args.ml25m_dir / "links.csv"),
            "movies_csv": str(args.ml25m_dir / "movies.csv"),
            "ratings_csv": str(ratings_path),
            "warehouse_query": WAREHOUSE_MOVIES_SQL.text.strip(),
        },
        "counts": counts,
        "rates": rates,
        "top20_matched_movies_by_rating_count": top20,
        "bottom20_matched_movies_with_ratings": bottom20,
        "outputs": {
            "json_report": str(args.report_out),
            "matched_csv": str(args.matched_out),
            "unmatched_warehouse_movies_csv": str(args.unmatched_warehouse_out),
        },
        "notes": [
            "Mapping key: ML-25M links.tmdbId equals dim_titles.source_id.",
            "Warehouse MOVIE rows are the source of truth; no new movies are imported.",
            "unmatched_warehouse_movies.csv contains existing warehouse movies that did not match ML-25M.",
        ],
    }
    args.report_out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\nML-25M mapping audit (read-only)")
    print("-" * 56)
    print(f"Warehouse MOVIE rows: {counts['warehouse_movie_rows']:,}")
    print(f"ML-25M movies rows: {counts['ml25m_movies_rows']:,}")
    print(f"ML-25M links rows: {counts['ml25m_links_rows']:,}")
    print(f"Links rows with tmdbId: {counts['ml25m_links_rows_with_tmdb_id']:,}")
    print(f"Matched warehouse movies via tmdbId: {counts['matched_warehouse_movies_via_tmdb_id']:,}")
    print(f"Match rate on warehouse MOVIE rows: {rates['match_rate_on_warehouse_movie_rows']:.2%}")
    print(f"Match rate on ML-25M links with tmdbId: {rates['match_rate_on_ml25m_links_with_tmdb_id']:.2%}")
    print(f"Scanned ratings rows: {counts['scanned_ratings_rows']:,}")
    print(f"Mappable ratings rows: {counts['mappable_ratings_rows']:,}")
    print(f"Distinct users in mappable ratings: {counts['distinct_users_in_mappable_ratings']:,}")
    print(f"Distinct rated movies mappable: {counts['distinct_rated_movies_mappable']:,}")
    print(f"Ratings per matched movie count stats: {counts['ratings_per_matched_movie_count_stats']}")
    print(f"Report: {args.report_out}")
    print(f"Matched CSV: {args.matched_out}")
    print(f"Unmatched warehouse CSV: {args.unmatched_warehouse_out}")


if __name__ == "__main__":
    main()
