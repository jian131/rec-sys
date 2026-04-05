"""
topup_etl.py
------------
Script bổ sung records để đạt mục tiêu 10,000.
Chỉ chạy các endpoint chưa dùng: now_playing, on_the_air, anime by type.
"""

import os
import sys
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

from etl.extract_tmdb import fetch_now_playing_movies, fetch_on_air_tv
from etl.extract_jikan import fetch_anime_by_type
from etl.transform_load import transform_and_load

load_dotenv()

GOAL = 10_000

def get_current_count(engine) -> int:
    with engine.connect() as conn:
        return conn.execute(text("SELECT COUNT(*) FROM dim_titles")).scalar()

def main():
    db_url = os.getenv("POSTGRES_URL")
    if not db_url:
        print("[ERROR] POSTGRES_URL không có trong .env")
        sys.exit(1)

    engine = create_engine(db_url, pool_pre_ping=True)

    current = get_current_count(engine)
    needed = GOAL - current
    print(f"\n{'━'*60}")
    print(f"  HybridRec Top-Up ETL")
    print(f"{'━'*60}")
    print(f"  Hiện có: {current:,} | Cần thêm: {needed:,} | Mục tiêu: {GOAL:,}\n")

    if needed <= 0:
        print(f"  ✅ Đã đạt mục tiêu {GOAL:,} records!")
        return

    steps = [
        ("[1/5] TMDB /movie/now_playing (30 trang)", "now_playing_movie",
         lambda: fetch_now_playing_movies(30), "MOVIE"),
        ("[2/5] TMDB /tv/on_the_air (30 trang)", "on_air_tv",
         lambda: fetch_on_air_tv(30), "TV_SHOW"),
        ("[3/5] Jikan anime type=movie (30 trang)", "jikan_movie",
         lambda: fetch_anime_by_type("movie", 30), "ANIME"),
        ("[4/5] Jikan anime type=ova (25 trang)", "jikan_ova",
         lambda: fetch_anime_by_type("ova", 25), "ANIME"),
        ("[5/5] Jikan anime type=ona (20 trang)", "jikan_ona",
         lambda: fetch_anime_by_type("ona", 20), "ANIME"),
    ]

    summary = {}
    for label, key, fetch_fn, title_type in steps:
        current = get_current_count(engine)
        if current >= GOAL:
            print(f"\n  ✅ Đã đủ {GOAL:,} records — bỏ qua bước còn lại.")
            break

        print(f"\n{label}...")
        raw = fetch_fn()
        result = transform_and_load(engine, raw, title_type)
        summary[key] = result
        print(f"  Fetched {result['fetched']:,} | Loaded {result['loaded']:,}")

    # Final count
    final = get_current_count(engine)
    print(f"\n{'━'*60}")
    print(f"  TOP-UP SUMMARY")
    print(f"{'━'*60}")
    for k, v in summary.items():
        print(f"  {k:<22} Fetched: {v['fetched']:>5}  Loaded: {v['loaded']:>5}")
    print(f"{'─'*60}")
    print(f"  Tổng unique records trong dim_titles: {final:,}")
    if final >= GOAL:
        print(f"  ✅ Đạt mục tiêu {GOAL:,} records!")
    else:
        print(f"  ⚠️  Còn thiếu {GOAL - final:,} records.")
    print(f"{'━'*60}\n")

if __name__ == "__main__":
    main()
