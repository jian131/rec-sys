import argparse
import sys
import time
from pathlib import Path

from dotenv import load_dotenv
load_dotenv()

import os
from sqlalchemy import create_engine, text

from etl.extract_tmdb import (
    fetch_popular_movies,
    fetch_popular_tv,
    fetch_top_rated_movies,
    fetch_upcoming_movies,
    fetch_top_rated_tv,
)
from etl.extract_jikan import fetch_top_anime, fetch_anime_by_status, fetch_seasons_anime
from etl.transform_load import transform_and_load

DB_SCHEMA = Path(__file__).parent / "db" / "schema.sql"


def init_schema(engine) -> None:
    sql = DB_SCHEMA.read_text(encoding="utf-8")
    with engine.begin() as conn:
        conn.execute(text(sql))
    print("  [DB] Schema đã sẵn sàng.")


def print_summary(totals: dict) -> None:
    print("\n" + "━" * 60)
    print("  ETL SUMMARY")
    print("━" * 60)
    grand_fetched = grand_loaded = 0
    for src, stats in totals.items():
        f, l = stats["fetched"], stats["loaded"]
        grand_fetched += f
        grand_loaded += l
        print(f"  {src:<18} Fetched: {f:>5}  Loaded: {l:>5}")
    print("─" * 60)
    print(f"  {'TOTAL':<18} Fetched: {grand_fetched:>5}  Loaded: {grand_loaded:>5}")
    print("━" * 60 + "\n")


def main(quick: bool = False, daily: bool = False) -> None:
    db_url = os.getenv("POSTGRES_URL")
    if not db_url:
        print("[ERROR] POSTGRES_URL chưa được cấu hình trong .env")
        sys.exit(1)

    print("\n" + "━" * 60)
    mode_label = " [QUICK MODE]" if quick else " [DAILY MODE]" if daily else ""
    print("  HybridRec ETL Pipeline" + mode_label)
    print("━" * 60)

    # Cấu hình số trang theo mode
    if quick:
        cfg = dict(
            pop_movie=1, top_movie=1, up_movie=1,
            pop_tv=1, top_tv=1,
            top_anime=1, airing=1, complete=1, seasons=2,
        )
    elif daily:
        cfg = dict(
            pop_movie=2, top_movie=2, up_movie=2,
            pop_tv=2, top_tv=2,
            top_anime=2, airing=2, complete=2, seasons=4,
        )
    else:
        cfg = dict(
            pop_movie=10, top_movie=150, up_movie=20,
            pop_tv=10, top_tv=150,
            top_anime=10, airing=20, complete=50, seasons=200,
        )

    # Kết nối DB
    print("\n[1/9] Kết nối PostgreSQL...")
    engine = create_engine(db_url, pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print("  Kết nối thành công.")
    except Exception as e:
        print(f"  [ERROR] Không thể kết nối DB: {e}")
        sys.exit(1)

    # Khởi tạo schema
    print("\n[2/9] Khởi tạo schema...")
    init_schema(engine)

    totals = {}

    # ── TMDB Movies ───────────────────────────────────────────
    print(f"\n[3/9] TMDB /movie/popular ({cfg['pop_movie']} trang)...")
    t0 = time.time()
    stats = transform_and_load(engine, fetch_popular_movies(cfg["pop_movie"]), "MOVIE")
    totals["popular_movie"] = stats
    print(f"  Xong trong {time.time()-t0:.1f}s")

    print(f"\n[4/9] TMDB /movie/top_rated ({cfg['top_movie']} trang)...")
    t0 = time.time()
    stats = transform_and_load(engine, fetch_top_rated_movies(cfg["top_movie"]), "MOVIE")
    totals["top_rated_movie"] = stats
    print(f"  Xong trong {time.time()-t0:.1f}s")

    print(f"\n[5/9] TMDB /movie/upcoming ({cfg['up_movie']} trang)...")
    t0 = time.time()
    stats = transform_and_load(engine, fetch_upcoming_movies(cfg["up_movie"]), "MOVIE")
    totals["upcoming_movie"] = stats
    print(f"  Xong trong {time.time()-t0:.1f}s")

    # ── TMDB TV ───────────────────────────────────────────────
    print(f"\n[6/9] TMDB /tv/popular ({cfg['pop_tv']} trang)...")
    t0 = time.time()
    stats = transform_and_load(engine, fetch_popular_tv(cfg["pop_tv"]), "TV_SHOW")
    totals["popular_tv"] = stats
    print(f"  Xong trong {time.time()-t0:.1f}s")

    print(f"\n[7/9] TMDB /tv/top_rated ({cfg['top_tv']} trang)...")
    t0 = time.time()
    stats = transform_and_load(engine, fetch_top_rated_tv(cfg["top_tv"]), "TV_SHOW")
    totals["top_rated_tv"] = stats
    print(f"  Xong trong {time.time()-t0:.1f}s")

    # ── Jikan Anime ───────────────────────────────────────────
    print(f"\n[8/9] Jikan top anime ({cfg['top_anime']} trang) + airing ({cfg['airing']}) + complete ({cfg['complete']})...")
    t0 = time.time()
    raw_anime = fetch_top_anime(cfg["top_anime"])
    raw_anime += fetch_anime_by_status("airing", cfg["airing"])
    raw_anime += fetch_anime_by_status("complete", cfg["complete"])
    stats = transform_and_load(engine, raw_anime, "ANIME")
    totals["jikan_anime"] = stats
    print(f"  Xong trong {time.time()-t0:.1f}s")

    print(f"\n[9/9] Jikan seasons (tối đa {cfg['seasons']} mùa)...")
    t0 = time.time()
    raw_seasons = fetch_seasons_anime(max_seasons=cfg["seasons"])
    stats = transform_and_load(engine, raw_seasons, "ANIME")
    totals["jikan_seasons"] = stats
    print(f"  Xong trong {time.time()-t0:.1f}s")

    print_summary(totals)

    # Kiểm tra mục tiêu 10,000
    with engine.connect() as conn:
        total_unique = conn.execute(text("SELECT COUNT(*) FROM dim_titles")).scalar()
    print(f"  Tổng unique records trong dim_titles: {total_unique:,}")
    if total_unique >= 10000:
        print("  ✅ Đạt mục tiêu 10,000+ records!\n")
    else:
        print(f"  ⚠️  Còn thiếu {10000 - total_unique:,} records để đạt mục tiêu.\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="HybridRec ETL Pipeline")
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        "--quick", action="store_true",
        help="Chạy nhanh với 1 trang mỗi nguồn để test logic"
    )
    mode_group.add_argument(
        "--daily", action="store_true",
        help="Incremental daily metadata refresh with bounded API pages",
    )
    args = parser.parse_args()
    main(quick=args.quick, daily=args.daily)
