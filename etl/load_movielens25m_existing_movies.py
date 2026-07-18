from __future__ import annotations

import argparse
import csv
import io
import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ML25M_DIR = ROOT / "data" / "raw" / "ml-25m"
DEFAULT_REPORT = ROOT / "reports" / "ml25m_load_report.json"

WAREHOUSE_MOVIES_SQL = """
    SELECT title_id, source_id, primary_title
    FROM dim_titles
    WHERE title_type = 'MOVIE'
"""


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


def connect():
    import psycopg2

    load_dotenv(ROOT / ".env")
    db_url = os.getenv("POSTGRES_URL")
    if not db_url:
        raise SystemExit("[ERROR] POSTGRES_URL is not configured in .env")
    return psycopg2.connect(db_url)


def load_mapping(conn, ml25m_dir: Path) -> pd.DataFrame:
    links_path = ml25m_dir / "links.csv"
    require_file(links_path)

    links = pd.read_csv(
        links_path,
        dtype={"movieId": "string", "imdbId": "string", "tmdbId": "string"},
        keep_default_na=False,
    )
    require_columns(links, "links.csv", {"movieId", "imdbId", "tmdbId"})
    links["movieId"] = pd.to_numeric(links["movieId"], errors="coerce")
    links = links.dropna(subset=["movieId"])
    links["movieId"] = links["movieId"].astype("int64")
    links["tmdb_id_norm"] = links["tmdbId"].map(normalize_external_id)

    with conn.cursor() as cur:
        cur.execute(WAREHOUSE_MOVIES_SQL)
        rows = cur.fetchall()

    warehouse = pd.DataFrame(rows, columns=["title_id", "source_id", "primary_title"])
    if warehouse.empty:
        raise SystemExit("[ERROR] No MOVIE rows found in dim_titles")
    warehouse["source_id_norm"] = warehouse["source_id"].map(normalize_external_id)

    mapping = links.merge(
        warehouse[["title_id", "source_id_norm"]],
        left_on="tmdb_id_norm",
        right_on="source_id_norm",
        how="inner",
    )
    mapping = mapping[["movieId", "title_id"]].drop_duplicates()
    mapping["movieId"] = mapping["movieId"].astype("int64")
    mapping["title_id"] = mapping["title_id"].astype("int64")
    return mapping


def load_existing_ml25m_users(conn, source_user_ids: pd.Series) -> pd.DataFrame:
    unique_ids = source_user_ids.dropna().astype("int64").drop_duplicates()
    if unique_ids.empty:
        return pd.DataFrame(columns=["source_user_id", "user_id"])

    usernames = [f"ml25m_user_{int(user_id)}" for user_id in unique_ids]
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT replace(username, 'ml25m_user_', '')::bigint AS source_user_id,
                   user_id
            FROM dim_users
            WHERE username = ANY(%s)
            """,
            (usernames,),
        )
        rows = cur.fetchall()

    return pd.DataFrame(rows, columns=["source_user_id", "user_id"])


def ensure_users(conn, source_user_ids: pd.Series) -> tuple[pd.DataFrame, int]:
    from psycopg2.extras import execute_values

    unique_ids = source_user_ids.dropna().astype("int64").drop_duplicates()
    if unique_ids.empty:
        return pd.DataFrame(columns=["source_user_id", "user_id"]), 0

    usernames = [f"ml25m_user_{int(user_id)}" for user_id in unique_ids]
    with conn.cursor() as cur:
        cur.execute("SELECT username FROM dim_users WHERE username = ANY(%s)", (usernames,))
        existing = {row[0] for row in cur.fetchall()}
        execute_values(
            cur,
            """
            INSERT INTO dim_users (username)
            VALUES %s
            ON CONFLICT (username) DO NOTHING
            """,
            [(username,) for username in usernames],
            page_size=10000,
        )
        execute_values(
            cur,
            """
            WITH input(username) AS (VALUES %s)
            SELECT replace(u.username, 'ml25m_user_', '')::bigint AS source_user_id,
                   u.user_id
            FROM dim_users u
            JOIN input i ON i.username = u.username
            """,
            [(username,) for username in usernames],
            template="(%s)",
            page_size=10000,
        )
        rows = cur.fetchall()

    return pd.DataFrame(rows, columns=["source_user_id", "user_id"]), len(set(usernames) - existing)


def ensure_dates(conn, rating_dates: pd.Series) -> tuple[pd.DataFrame, int]:
    from psycopg2.extras import execute_values

    unique_dates = sorted({value for value in rating_dates.dropna()})
    if not unique_dates:
        return pd.DataFrame(columns=["full_date", "date_id"]), 0

    with conn.cursor() as cur:
        cur.execute("SELECT full_date FROM dim_dates WHERE full_date = ANY(%s)", (unique_dates,))
        existing = {row[0] for row in cur.fetchall()}
        rows = [
            (
                value,
                value.year,
                value.month,
                ((value.month - 1) // 3) + 1,
                value.isoweekday(),
            )
            for value in unique_dates
        ]
        execute_values(
            cur,
            """
            INSERT INTO dim_dates (full_date, year, month, quarter, day_of_week)
            VALUES %s
            ON CONFLICT (full_date) DO NOTHING
            """,
            rows,
            page_size=10000,
        )
        cur.execute(
            """
            SELECT full_date, date_id
            FROM dim_dates
            WHERE full_date = ANY(%s)
            """,
            (unique_dates,),
        )
        date_rows = cur.fetchall()

    return pd.DataFrame(date_rows, columns=["full_date", "date_id"]), len(set(unique_dates) - existing)


def existing_pairs(conn, user_ids: list[int], title_ids: list[int]) -> set[tuple[int, int]]:
    if not user_ids or not title_ids:
        return set()
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT user_id, title_id
            FROM fact_ratings
            WHERE user_id = ANY(%s)
              AND title_id = ANY(%s)
            """,
            (user_ids, title_ids),
        )
        return {(int(user_id), int(title_id)) for user_id, title_id in cur.fetchall()}


def copy_fact_ratings(conn, rows: pd.DataFrame) -> int:
    if rows.empty:
        return 0

    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    for row in rows.itertuples(index=False):
        writer.writerow(
            [
                int(row.user_id),
                int(row.title_id),
                int(row.date_id),
                float(row.rating_score),
                row.rated_at.isoformat(sep=" "),
            ]
        )
    buffer.seek(0)

    with conn.cursor() as cur:
        cur.copy_expert(
            """
            COPY fact_ratings (user_id, title_id, date_id, rating_score, rated_at)
            FROM STDIN WITH (FORMAT CSV)
            """,
            buffer,
        )
    return len(rows)


def prepare_chunk(chunk: pd.DataFrame, mapping: pd.DataFrame) -> pd.DataFrame:
    required = {"userId", "movieId", "rating", "timestamp"}
    require_columns(chunk, "ratings.csv", required)

    ratings = chunk.copy()
    ratings["movieId"] = pd.to_numeric(ratings["movieId"], errors="coerce")
    ratings["userId"] = pd.to_numeric(ratings["userId"], errors="coerce")
    ratings["rating"] = pd.to_numeric(ratings["rating"], errors="coerce")
    ratings["timestamp"] = pd.to_numeric(ratings["timestamp"], errors="coerce")
    ratings = ratings.dropna(subset=["movieId", "userId", "rating", "timestamp"])
    ratings = ratings[(ratings["rating"] >= 0.5) & (ratings["rating"] <= 5.0)]
    ratings["movieId"] = ratings["movieId"].astype("int64")
    ratings["userId"] = ratings["userId"].astype("int64")

    ratings = ratings.merge(mapping, on="movieId", how="inner")
    if ratings.empty:
        return ratings

    ratings["rating_score"] = ratings["rating"].astype(float) * 2.0
    ratings["rated_at"] = pd.to_datetime(ratings["timestamp"], unit="s", utc=True).dt.tz_localize(None)
    ratings["rating_date"] = ratings["rated_at"].dt.date
    return ratings


def apply_caps(
    prepared: pd.DataFrame,
    selected_per_movie: Counter[int],
    limit_remaining: int | None,
    max_ratings_per_movie: int | None,
) -> tuple[pd.DataFrame, int]:
    if prepared.empty:
        return prepared, 0

    accepted_indices: list[int] = []
    skipped_cap = 0
    for idx, movie_id in zip(prepared.index, prepared["movieId"]):
        movie_id = int(movie_id)
        if max_ratings_per_movie is not None and selected_per_movie[movie_id] >= max_ratings_per_movie:
            skipped_cap += 1
            continue
        accepted_indices.append(idx)
        selected_per_movie[movie_id] += 1
        if limit_remaining is not None and len(accepted_indices) >= limit_remaining:
            break

    return prepared.loc[accepted_indices].copy(), skipped_cap


def dedupe_source_pairs(rows: pd.DataFrame, seen_source_pairs: set[tuple[int, int]]) -> tuple[pd.DataFrame, int]:
    if rows.empty:
        return rows, 0

    keep_indices: list[int] = []
    skipped = 0
    for idx, user_id, title_id in zip(rows.index, rows["userId"], rows["title_id"]):
        pair = (int(user_id), int(title_id))
        if pair in seen_source_pairs:
            skipped += 1
            continue
        seen_source_pairs.add(pair)
        keep_indices.append(idx)
    return rows.loc[keep_indices].copy(), skipped


def fetch_final_counts(conn) -> dict:
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM fact_ratings;")
        fact_total = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM dim_users WHERE username LIKE 'ml25m_user_%';")
        ml25m_users = cur.fetchone()[0]
        cur.execute("SELECT COUNT(*) FROM dim_users WHERE username LIKE 'ml_user_%';")
        ml_small_users = cur.fetchone()[0]
        cur.execute(
            """
            SELECT t.title_type, COUNT(*) AS rating_count
            FROM fact_ratings f
            JOIN dim_titles t ON f.title_id = t.title_id
            GROUP BY t.title_type
            ORDER BY rating_count DESC
            """
        )
        by_type = [{"title_type": row[0], "rating_count": row[1]} for row in cur.fetchall()]
        cur.execute(
            """
            SELECT MIN(f.rating_score), MAX(f.rating_score), ROUND(AVG(f.rating_score)::numeric, 4)
            FROM fact_ratings f
            JOIN dim_users u ON f.user_id = u.user_id
            WHERE u.username LIKE 'ml25m_user_%'
            """
        )
        row = cur.fetchone()
    return {
        "fact_ratings_total": fact_total,
        "ml_user_small_count": ml_small_users,
        "ml25m_user_count": ml25m_users,
        "ratings_by_title_type": by_type,
        "ml25m_rating_score_stats": {
            "min": float(row[0]) if row and row[0] is not None else None,
            "max": float(row[1]) if row and row[1] is not None else None,
            "avg": float(row[2]) if row and row[2] is not None else None,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Load ML-25M ratings for existing warehouse movies only")
    parser.add_argument("--ml25m-dir", type=Path, default=DEFAULT_ML25M_DIR)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--limit", type=int, default=None, help="Maximum selected mappable ratings")
    parser.add_argument("--chunk-size", type=int, default=100_000)
    parser.add_argument("--max-ratings-per-movie", type=int, default=None)
    parser.add_argument("--report-out", type=Path, default=DEFAULT_REPORT)
    args = parser.parse_args()

    ratings_path = args.ml25m_dir / "ratings.csv"
    require_file(ratings_path)
    if args.limit is not None and args.limit <= 0:
        raise SystemExit("[ERROR] --limit must be positive")
    if args.chunk_size <= 0:
        raise SystemExit("[ERROR] --chunk-size must be positive")
    if args.max_ratings_per_movie is not None and args.max_ratings_per_movie <= 0:
        raise SystemExit("[ERROR] --max-ratings-per-movie must be positive")

    conn = connect()
    conn.autocommit = False
    mapping = load_mapping(conn, args.ml25m_dir)
    matched_movies = int(mapping["movieId"].nunique())

    scanned_rows = 0
    mappable_rows_before_caps = 0
    selected_rows = 0
    inserted_rows = 0
    inserted_users = 0
    inserted_dates = 0
    skipped_existing = 0
    skipped_source_duplicates = 0
    skipped_by_movie_cap = 0
    selected_users: set[int] = set()
    selected_movies: set[int] = set()
    selected_per_movie: Counter[int] = Counter()
    seen_source_pairs: set[tuple[int, int]] = set()
    rating_min = None
    rating_max = None
    rating_sum = 0.0

    try:
        chunks = pd.read_csv(ratings_path, chunksize=args.chunk_size)
        for chunk in chunks:
            scanned_rows += int(len(chunk))
            prepared = prepare_chunk(chunk, mapping)
            mappable_rows_before_caps += int(len(prepared))
            if prepared.empty:
                continue

            remaining = args.limit - selected_rows if args.limit is not None else None
            if remaining is not None and remaining <= 0:
                break

            selected, skipped_cap = apply_caps(
                prepared,
                selected_per_movie=selected_per_movie,
                limit_remaining=remaining,
                max_ratings_per_movie=args.max_ratings_per_movie,
            )
            skipped_by_movie_cap += skipped_cap
            if selected.empty:
                continue

            selected, skipped_dupes = dedupe_source_pairs(selected, seen_source_pairs)
            skipped_source_duplicates += skipped_dupes
            if selected.empty:
                continue

            selected_rows += int(len(selected))
            selected_users.update(int(value) for value in selected["userId"].unique())
            selected_movies.update(int(value) for value in selected["movieId"].unique())
            rating_min = float(selected["rating_score"].min()) if rating_min is None else min(rating_min, float(selected["rating_score"].min()))
            rating_max = float(selected["rating_score"].max()) if rating_max is None else max(rating_max, float(selected["rating_score"].max()))
            rating_sum += float(selected["rating_score"].sum())

            if not args.execute:
                user_map = load_existing_ml25m_users(conn, selected["userId"])
                if not user_map.empty:
                    dry_rows = selected.merge(user_map, left_on="userId", right_on="source_user_id", how="inner")
                    if not dry_rows.empty:
                        pairs = existing_pairs(
                            conn,
                            [int(value) for value in dry_rows["user_id"].unique()],
                            [int(value) for value in dry_rows["title_id"].unique()],
                        )
                        if pairs:
                            mask = dry_rows.apply(
                                lambda row: (int(row["user_id"]), int(row["title_id"])) in pairs,
                                axis=1,
                            )
                            skipped_existing += int(mask.sum())
            else:
                user_map, new_users = ensure_users(conn, selected["userId"])
                date_map, new_dates = ensure_dates(conn, selected["rating_date"])
                inserted_users += new_users
                inserted_dates += new_dates
                selected = selected.merge(user_map, left_on="userId", right_on="source_user_id", how="inner")
                selected = selected.merge(date_map, left_on="rating_date", right_on="full_date", how="inner")
                to_copy = selected[["user_id", "title_id", "date_id", "rating_score", "rated_at"]].copy()
                before_dedupe = len(to_copy)
                to_copy = to_copy.drop_duplicates(subset=["user_id", "title_id"], keep="first")
                skipped_source_duplicates += before_dedupe - len(to_copy)
                pairs = existing_pairs(
                    conn,
                    [int(value) for value in to_copy["user_id"].unique()],
                    [int(value) for value in to_copy["title_id"].unique()],
                )
                if pairs:
                    mask = to_copy.apply(
                        lambda row: (int(row["user_id"]), int(row["title_id"])) in pairs,
                        axis=1,
                    )
                    skipped_existing += int(mask.sum())
                    to_copy = to_copy.loc[~mask]
                inserted = copy_fact_ratings(conn, to_copy)
                conn.commit()
                inserted_rows += inserted
                print(
                    f"Progress: scanned={scanned_rows:,}, selected={selected_rows:,}, "
                    f"inserted={inserted_rows:,}, skipped_existing={skipped_existing:,}",
                    flush=True,
                )

            if args.limit is not None and selected_rows >= args.limit:
                break

        final_counts = fetch_final_counts(conn) if args.execute else None
        estimated_insert_rows = max(selected_rows - skipped_existing - skipped_source_duplicates, 0)
        summary = {
            "generated_at": utc_now(),
            "mode": "EXECUTE" if args.execute else "DRY-RUN",
            "config": {
                "ml25m_dir": str(args.ml25m_dir),
                "limit": args.limit,
                "chunk_size": args.chunk_size,
                "max_ratings_per_movie": args.max_ratings_per_movie,
                "namespace": "ml25m_user_{userId}",
            },
            "matched_warehouse_movies": matched_movies,
            "scanned_ratings_rows": scanned_rows,
            "mappable_ratings_before_caps": mappable_rows_before_caps,
            "selected_mappable_ratings": selected_rows,
            "distinct_users": len(selected_users),
            "distinct_movies": len(selected_movies),
            "estimated_insert_rows": estimated_insert_rows if not args.execute else None,
            "inserted_users": inserted_users,
            "inserted_dates": inserted_dates,
            "inserted_fact_ratings": inserted_rows,
            "skipped_existing": skipped_existing,
            "skipped_source_duplicates": skipped_source_duplicates,
            "skipped_by_movie_cap": skipped_by_movie_cap,
            "rating_score_stats_expected_or_loaded": {
                "min": rating_min,
                "max": rating_max,
                "avg": round(rating_sum / selected_rows, 6) if selected_rows else None,
            },
            "final_counts": final_counts,
        }
        args.report_out.parent.mkdir(parents=True, exist_ok=True)
        args.report_out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

        print("\nML-25M existing movies loader summary")
        print("-" * 56)
        print(f"Mode: {summary['mode']}")
        print(f"Config: limit={args.limit}, chunk_size={args.chunk_size}, max_ratings_per_movie={args.max_ratings_per_movie}")
        print(f"Matched warehouse movies: {matched_movies:,}")
        print(f"Scanned ratings rows: {scanned_rows:,}")
        print(f"Mappable ratings before caps: {mappable_rows_before_caps:,}")
        print(f"Selected mappable ratings: {selected_rows:,}")
        print(f"Distinct users: {len(selected_users):,}")
        print(f"Distinct movies: {len(selected_movies):,}")
        print(f"Estimated insert rows: {summary['estimated_insert_rows'] if not args.execute else 'n/a'}")
        print(f"Inserted users: {inserted_users:,}")
        print(f"Inserted dates: {inserted_dates:,}")
        print(f"Inserted fact_ratings: {inserted_rows:,}")
        print(f"Skipped existing: {skipped_existing:,}")
        print(f"Skipped source duplicate pairs: {skipped_source_duplicates:,}")
        print(f"Skipped by movie cap: {skipped_by_movie_cap:,}")
        print(f"Rating score stats: {summary['rating_score_stats_expected_or_loaded']}")
        if final_counts:
            print(f"Final counts: {json.dumps(final_counts, ensure_ascii=False)}")
        print(f"Report: {args.report_out}")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
