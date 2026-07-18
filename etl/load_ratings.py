from __future__ import annotations

import argparse
import csv
import io
import os
from datetime import date, datetime
from pathlib import Path

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_RATING_CSV = ROOT / "data" / "raw" / "rating.csv"
DEFAULT_ANIME_CSV = ROOT / "data" / "raw" / "anime.csv"
KAGGLE_URL = "https://www.kaggle.com/datasets/CooperUnion/anime-recommendations-database"


def require_input_files(rating_csv: Path, anime_csv: Path) -> None:
    missing = [str(path) for path in (rating_csv, anime_csv) if not path.exists()]
    if missing:
        print("[ERROR] Missing required Kaggle CSV file(s):")
        for path in missing:
            print(f"  - {path}")
        print("\nDownload the dataset from:")
        print(f"  {KAGGLE_URL}")
        print("\nThen place these files in data/raw/:")
        print("  - rating.csv")
        print("  - anime.csv")
        raise SystemExit(2)


def connect():
    import psycopg2

    load_dotenv()
    db_url = os.getenv("POSTGRES_URL")
    if not db_url:
        raise SystemExit("[ERROR] POSTGRES_URL is not configured in .env")
    return psycopg2.connect(db_url)


def get_date_id(conn, load_date: date) -> int:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO dim_dates (full_date, year, month, quarter, day_of_week)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (full_date) DO NOTHING
            """,
            (
                load_date,
                load_date.year,
                load_date.month,
                ((load_date.month - 1) // 3) + 1,
                load_date.isoweekday(),
            ),
        )
        cur.execute("SELECT date_id FROM dim_dates WHERE full_date = %s", (load_date,))
        row = cur.fetchone()
    if not row:
        raise RuntimeError(f"Could not resolve date_id for {load_date}")
    return int(row[0])


def load_anime_title_map(conn) -> pd.DataFrame:
    import pandas as pd

    return pd.read_sql_query(
        """
        SELECT source_id::bigint AS anime_id, title_id
        FROM dim_titles
        WHERE title_type = 'ANIME'
        """,
        conn,
    )


def ensure_users(conn, source_user_ids: pd.Series) -> pd.DataFrame:
    import pandas as pd
    from psycopg2.extras import execute_values

    unique_ids = source_user_ids.dropna().astype("int64").drop_duplicates()
    if unique_ids.empty:
        return pd.DataFrame(columns=["source_user_id", "user_id"])

    usernames = [(f"mal_user_{int(user_id)}",) for user_id in unique_ids]
    with conn.cursor() as cur:
        execute_values(
            cur,
            """
            INSERT INTO dim_users (username)
            VALUES %s
            ON CONFLICT (username) DO NOTHING
            """,
            usernames,
            page_size=10000,
        )
        query_values = [(name[0],) for name in usernames]
        execute_values(
            cur,
            """
            WITH input(username) AS (VALUES %s)
            SELECT replace(u.username, 'mal_user_', '')::bigint AS source_user_id,
                   u.user_id
            FROM dim_users u
            JOIN input i ON i.username = u.username
            """,
            query_values,
            template="(%s)",
            page_size=10000,
        )
        rows = cur.fetchall()

    return pd.DataFrame(rows, columns=["source_user_id", "user_id"])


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
                row.rated_at,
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


def log_progress(loaded: int, next_log: int) -> int:
    while loaded >= next_log:
        print(f"Loaded {next_log:,} fact_ratings rows")
        next_log += 100_000
    return next_log


def main() -> None:
    parser = argparse.ArgumentParser(description="Load MAL ratings into fact_ratings")
    parser.add_argument("--rating-csv", type=Path, default=DEFAULT_RATING_CSV)
    parser.add_argument("--anime-csv", type=Path, default=DEFAULT_ANIME_CSV)
    parser.add_argument("--chunksize", type=int, default=100_000)
    parser.add_argument("--target", type=int, default=1_000_000)
    args = parser.parse_args()

    require_input_files(args.rating_csv, args.anime_csv)

    import pandas as pd

    conn = connect()
    conn.autocommit = False
    loaded_total = 0
    scanned_total = 0
    next_log = 100_000
    load_date = date.today()
    rated_at = datetime.combine(load_date, datetime.min.time()).isoformat(sep=" ")

    try:
        date_id = get_date_id(conn, load_date)
        title_map = load_anime_title_map(conn)
        if title_map.empty:
            raise SystemExit("[ERROR] No ANIME rows found in dim_titles; cannot map anime_id to title_id")

        for chunk in pd.read_csv(args.rating_csv, chunksize=args.chunksize):
            required = {"user_id", "anime_id", "rating"}
            missing_cols = required - set(chunk.columns)
            if missing_cols:
                raise SystemExit(f"[ERROR] rating.csv missing columns: {sorted(missing_cols)}")

            scanned_total += len(chunk)
            valid = chunk.loc[chunk["rating"] != -1, ["user_id", "anime_id", "rating"]].copy()
            valid = valid.merge(title_map, on="anime_id", how="inner")
            if valid.empty:
                continue

            remaining = args.target - loaded_total
            if remaining <= 0:
                break
            valid = valid.head(remaining)

            user_map = ensure_users(conn, valid["user_id"])
            valid = valid.merge(user_map, left_on="user_id", right_on="source_user_id", how="inner")
            valid["date_id"] = date_id
            valid["rating_score"] = valid["rating"].astype(float)
            valid["rated_at"] = rated_at

            to_copy = valid[["user_id_y", "title_id", "date_id", "rating_score", "rated_at"]]
            to_copy = to_copy.rename(columns={"user_id_y": "user_id"})
            loaded = copy_fact_ratings(conn, to_copy)
            conn.commit()

            loaded_total += loaded
            next_log = log_progress(loaded_total, next_log)

            if loaded_total >= args.target:
                break

        print(f"Scanned {scanned_total:,} CSV rows")
        print(f"Loaded {loaded_total:,} fact_ratings rows")
        if loaded_total < args.target:
            print(f"[WARN] Target not reached; missing {args.target - loaded_total:,} rows")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
