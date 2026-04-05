"""
etl/extract_tmdb.py
-------------------
Thu thập phim phổ biến (MOVIE) và TV show phổ biến (TV_SHOW) từ TMDB API.
Trả về list raw dict chưa qua transform.
"""

import os
import time

import requests

TMDB_BASE = "https://api.themoviedb.org/3"
POSTER_BASE = "https://image.tmdb.org/t/p/w500"


def _build_headers() -> dict:
    token = os.getenv("TMDB_READ_ACCESS_TOKEN")
    if not token:
        raise EnvironmentError("TMDB_READ_ACCESS_TOKEN chưa được cấu hình trong .env")
    return {"accept": "application/json", "Authorization": f"Bearer {token}"}


def _fetch_page(url: str, headers: dict, params: dict, retries: int = 3) -> list:
    """Gọi một trang API với retry khi gặp lỗi mạng hoặc 5xx."""
    for attempt in range(1, retries + 1):
        try:
            r = requests.get(url, headers=headers, params=params, timeout=15)
            if r.status_code == 429:
                wait = int(r.headers.get("Retry-After", 10))
                print(f"    [WARN] Rate limit TMDB — chờ {wait}s")
                time.sleep(wait)
                continue
            if r.status_code == 200:
                return r.json().get("results", [])
            print(f"    [WARN] HTTP {r.status_code} tại {url} (lần {attempt})")
        except requests.RequestException as e:
            print(f"    [WARN] Request lỗi: {e} (lần {attempt})")
        time.sleep(2 ** attempt)
    return []


def fetch_popular_movies(pages: int = 10) -> list[dict]:
    """Fetch popular movies từ TMDB, tối đa `pages` trang."""
    headers = _build_headers()
    results = []
    print(f"  [TMDB] Bắt đầu fetch {pages} trang phim...")
    for page in range(1, pages + 1):
        items = _fetch_page(
            f"{TMDB_BASE}/movie/popular",
            headers,
            {"language": "en-US", "page": page},
        )
        results.extend(items)
        print(f"    Trang {page:>2}/{pages} — +{len(items)} phim (tổng: {len(results)})")
        time.sleep(0.3)
    return results


def fetch_popular_tv(pages: int = 10) -> list[dict]:
    """Fetch popular TV shows từ TMDB, tối đa `pages` trang."""
    headers = _build_headers()
    results = []
    print(f"  [TMDB] Bắt đầu fetch {pages} trang TV show...")
    for page in range(1, pages + 1):
        items = _fetch_page(
            f"{TMDB_BASE}/tv/popular",
            headers,
            {"language": "en-US", "page": page},
        )
        results.extend(items)
        print(f"    Trang {page:>2}/{pages} — +{len(items)} TV (tổng: {len(results)})")
        time.sleep(0.3)
    return results


def fetch_top_rated_movies(pages: int = 50) -> list[dict]:
    """Fetch top-rated movies từ TMDB."""
    headers = _build_headers()
    results = []
    print(f"  [TMDB] Bắt đầu fetch {pages} trang top-rated movies...")
    for page in range(1, pages + 1):
        items = _fetch_page(
            f"{TMDB_BASE}/movie/top_rated",
            headers,
            {"language": "en-US", "page": page},
        )
        results.extend(items)
        print(f"    Trang {page:>2}/{pages} — +{len(items)} phim (tổng: {len(results)})")
        time.sleep(0.3)
    return results


def fetch_upcoming_movies(pages: int = 20) -> list[dict]:
    """Fetch upcoming movies từ TMDB."""
    headers = _build_headers()
    results = []
    print(f"  [TMDB] Bắt đầu fetch {pages} trang upcoming movies...")
    for page in range(1, pages + 1):
        items = _fetch_page(
            f"{TMDB_BASE}/movie/upcoming",
            headers,
            {"language": "en-US", "page": page},
        )
        results.extend(items)
        print(f"    Trang {page:>2}/{pages} — +{len(items)} phim (tổng: {len(results)})")
        time.sleep(0.3)
    return results


def fetch_top_rated_tv(pages: int = 50) -> list[dict]:
    """Fetch top-rated TV shows từ TMDB."""
    headers = _build_headers()
    results = []
    print(f"  [TMDB] Bắt đầu fetch {pages} trang top-rated TV...")
    for page in range(1, pages + 1):
        items = _fetch_page(
            f"{TMDB_BASE}/tv/top_rated",
            headers,
            {"language": "en-US", "page": page},
        )
        results.extend(items)
        print(f"    Trang {page:>2}/{pages} — +{len(items)} TV (tổng: {len(results)})")
        time.sleep(0.3)
    return results


def fetch_now_playing_movies(pages: int = 30) -> list[dict]:
    """Fetch now playing movies từ TMDB."""
    headers = _build_headers()
    results = []
    print(f"  [TMDB] Bắt đầu fetch {pages} trang now playing movies...")
    for page in range(1, pages + 1):
        items = _fetch_page(
            f"{TMDB_BASE}/movie/now_playing",
            headers,
            {"language": "en-US", "page": page},
        )
        if not items:
            print(f"    Trang {page:>2} — hết dữ liệu, dừng.")
            break
        results.extend(items)
        print(f"    Trang {page:>2}/{pages} — +{len(items)} phim (tổng: {len(results)})")
        time.sleep(0.3)
    return results


def fetch_on_air_tv(pages: int = 30) -> list[dict]:
    """Fetch TV shows đang phát sóng từ TMDB."""
    headers = _build_headers()
    results = []
    print(f"  [TMDB] Bắt đầu fetch {pages} trang on-air TV...")
    for page in range(1, pages + 1):
        items = _fetch_page(
            f"{TMDB_BASE}/tv/on_the_air",
            headers,
            {"language": "en-US", "page": page},
        )
        if not items:
            print(f"    Trang {page:>2} — hết dữ liệu, dừng.")
            break
        results.extend(items)
        print(f"    Trang {page:>2}/{pages} — +{len(items)} TV (tổng: {len(results)})")
        time.sleep(0.3)
    return results
