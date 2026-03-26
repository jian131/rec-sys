"""
HybridRec — Tuần 1-2: Khảo Sát API
====================================
Xác minh kết nối và kiểm tra response của TMDB API và Jikan API.

Chạy:
    python exploration/api_test.py
"""

import json
import os
import sys
import time

import requests
from dotenv import load_dotenv

# ─── Nạp biến môi trường từ .env (không bao giờ hardcode key) ───────────────
load_dotenv()
TMDB_TOKEN = os.getenv("TMDB_READ_ACCESS_TOKEN")
JIKAN_BASE = os.getenv("JIKAN_API_BASE_URL", "https://api.jikan.moe/v4")
TMDB_BASE = "https://api.themoviedb.org/3"

# ─── Màu ANSI ────────────────────────────────────────────────────────────────
GRN = "\033[92m"
RED = "\033[91m"
CYN = "\033[96m"
YLW = "\033[93m"
BLD = "\033[1m"
DIM = "\033[2m"
RST = "\033[0m"

LINE = f"{DIM}{'─' * 52}{RST}"


def header(title: str) -> None:
    print(f"\n{BLD}{CYN}{'━' * 52}{RST}")
    print(f"{BLD}{CYN}  {title}{RST}")
    print(f"{BLD}{CYN}{'━' * 52}{RST}")


def ok(label: str, detail: str = "") -> None:
    print(f"  {GRN}✅ PASS{RST}  {BLD}{label}{RST}")
    if detail:
        print(f"  {DIM}      {detail}{RST}")


def fail(label: str, detail: str = "") -> None:
    print(f"  {RED}❌ FAIL{RST}  {BLD}{label}{RST}")
    if detail:
        print(f"  {RED}      {detail}{RST}")


def section(title: str) -> None:
    print(f"\n  {YLW}{title}{RST}")
    print(f"  {LINE}")


# ════════════════════════════════════════════════════════════════
# 1. TMDB API — GET /discover/movie
#    Mục đích: Xác nhận token hợp lệ và lấy danh sách phim đầu tiên
# ════════════════════════════════════════════════════════════════
header("TMDB API  ·  GET /discover/movie")

if not TMDB_TOKEN:
    fail("TMDB_READ_ACCESS_TOKEN", "Chưa cấu hình trong .env — dừng kiểm tra TMDB.")
    sys.exit(1)

tmdb_headers = {
    "accept": "application/json",
    "Authorization": f"Bearer {TMDB_TOKEN}",
}

try:
    resp = requests.get(
        f"{TMDB_BASE}/discover/movie",
        headers=tmdb_headers,
        params={"language": "en-US", "sort_by": "popularity.desc", "page": 1},
        timeout=10,
    )
    resp.raise_for_status()
    data = resp.json()

    total_results = data.get("total_results", 0)
    total_pages = data.get("total_pages", 0)
    movies = data.get("results", [])[:3]

    ok("Kết nối thành công", f"HTTP {resp.status_code} — {total_results:,} phim ({total_pages:,} trang)")

    section("Top 3 phim phổ biến nhất (theo TMDB)")
    for i, m in enumerate(movies, 1):
        print(f"  {i}. {BLD}{m.get('title', 'N/A')}{RST}")
        print(f"     Ngày phát hành : {m.get('release_date', 'N/A')}")
        print(f"     Điểm trung bình: {m.get('vote_average', 0):.1f}/10  "
              f"({m.get('vote_count', 0):,} lượt)")
        print(f"     TMDB ID        : {m.get('id')}")
        if i < 3:
            print()

    section("Mẫu trường dữ liệu có sẵn từ endpoint này")
    sample_keys = list(movies[0].keys()) if movies else []
    print(f"  {', '.join(sample_keys)}")

except requests.exceptions.Timeout:
    fail("TMDB API", "Timeout sau 10 giây")
    sys.exit(1)
except requests.exceptions.RequestException as e:
    fail("TMDB API", str(e))
    sys.exit(1)


# ════════════════════════════════════════════════════════════════
# 2. Jikan API — GET /anime (top anime by score)
#    Mục đích: Xác nhận endpoint hoạt động và xem cấu trúc response
#    Lưu ý: Jikan giới hạn 3 req/s — delay trước khi gọi
# ════════════════════════════════════════════════════════════════
header("Jikan API  ·  GET /anime  (MyAnimeList)")

time.sleep(0.4)   # Tuân thủ rate limit: 3 req/s

try:
    resp = requests.get(
        f"{JIKAN_BASE}/anime",
        params={"order_by": "score", "sort": "desc", "limit": 3, "page": 1},
        timeout=10,
    )
    resp.raise_for_status()
    data = resp.json()

    pagination = data.get("pagination", {})
    animes = data.get("data", [])[:3]

    ok(
        "Kết nối thành công",
        f"HTTP {resp.status_code} — "
        f"{pagination.get('items', {}).get('total', 'N/A'):,} anime "
        f"({pagination.get('last_visible_page', 'N/A')} trang)"
        if isinstance(pagination.get("items"), dict) else f"HTTP {resp.status_code}",
    )

    section("Top 3 anime điểm cao nhất (theo MAL Score)")
    for i, a in enumerate(animes, 1):
        genres = [g["name"] for g in a.get("genres", [])[:3]]
        studios = [s["name"] for s in a.get("studios", [])[:2]]
        print(f"  {i}. {BLD}{a.get('title', 'N/A')}{RST}")
        print(f"     MAL ID  : {a.get('mal_id')}")
        print(f"     Điểm    : {a.get('score', 'N/A')}/10  "
              f"({a.get('scored_by', 0):,} lượt)")
        print(f"     Số tập  : {a.get('episodes', 'N/A')}")
        print(f"     Studio  : {', '.join(studios) if studios else 'N/A'}")
        print(f"     Thể loại: {', '.join(genres) if genres else 'N/A'}")
        if i < 3:
            print()

    section("Mẫu trường dữ liệu có sẵn từ endpoint này")
    sample_keys = list(animes[0].keys()) if animes else []
    print(f"  {', '.join(sample_keys)}")

except requests.exceptions.Timeout:
    fail("Jikan API", "Timeout sau 10 giây")
    sys.exit(1)
except requests.exceptions.RequestException as e:
    fail("Jikan API", str(e))
    sys.exit(1)


# ════════════════════════════════════════════════════════════════
# Tổng kết
# ════════════════════════════════════════════════════════════════
print(f"\n{BLD}{'━' * 52}{RST}")
print(f"{GRN}{BLD}  Khảo sát hoàn tất — cả 2 API đều phản hồi đúng.{RST}")
print(f"{DIM}  Sẵn sàng cho Tuần 3-4: xây dựng ETL pipeline.{RST}")
print(f"{BLD}{'━' * 52}{RST}\n")
