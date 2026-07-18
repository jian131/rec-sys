import os
import time

import requests


def _get_base() -> str:
    return os.getenv("JIKAN_API_BASE_URL", "https://api.jikan.moe/v4")


def _fetch_page(url: str, params: dict, retries: int = 3) -> list:
    for attempt in range(1, retries + 1):
        try:
            r = requests.get(url, params=params, timeout=15)
            if r.status_code == 429:
                wait = int(r.headers.get("Retry-After", 3))
                print(f"    [WARN] Rate limit Jikan — chờ {wait}s")
                time.sleep(wait)
                continue
            if r.status_code == 200:
                return r.json().get("data", [])
            print(f"    [WARN] HTTP {r.status_code} tại {url} (lần {attempt})")
        except requests.RequestException as e:
            print(f"    [WARN] Request lỗi: {e} (lần {attempt})")
        time.sleep(2 ** attempt)
    return []


def fetch_top_anime(pages: int = 10) -> list[dict]:
    base = _get_base()
    results = []
    print(f"  [Jikan] Bắt đầu fetch {pages} trang top anime...")
    for page in range(1, pages + 1):
        items = _fetch_page(
            f"{base}/top/anime",
            {"page": page, "limit": 25},
        )
        results.extend(items)
        print(f"    Trang {page:>2}/{pages} — +{len(items)} anime (tổng: {len(results)})")
        time.sleep(1)
    return results


def fetch_anime_by_status(status: str, pages: int = 20) -> list[dict]:
    base = _get_base()
    results = []
    print(f"  [Jikan] Bắt đầu fetch {pages} trang anime status={status}...")
    for page in range(1, pages + 1):
        items = _fetch_page(
            f"{base}/anime",
            {"status": status, "page": page, "limit": 25},
        )
        if not items:
            print(f"    Trang {page:>2} — không còn dữ liệu, dừng sớm.")
            break
        results.extend(items)
        print(f"    Trang {page:>2}/{pages} — +{len(items)} anime (tổng: {len(results)})")
        time.sleep(1)
    return results


def fetch_seasons_anime(max_seasons: int = 60) -> list[dict]:
    base = _get_base()
    results = []

    print(f"  [Jikan] Lấy danh sách seasons...")
    try:
        r = requests.get(f"{base}/seasons", timeout=15)
        if r.status_code != 200:
            print(f"    [WARN] /seasons trả về HTTP {r.status_code} — bỏ qua.")
            return results
        season_list = r.json().get("data", [])
    except requests.RequestException as e:
        print(f"    [WARN] Lỗi khi gọi /seasons: {e}")
        return results

    time.sleep(1)
    print(f"    Tìm thấy {len(season_list)} năm có dữ liệu.")

    # Jikan trả về season_list theo thứ tự mới → cũ (index 0 = năm mới nhất)
    # Duyệt trực tiếp để lấy mùa gần nhất trước (nhiều anime hơn)
    call_count = 0
    for entry in season_list:
        if call_count >= max_seasons:
            break
        year = entry.get("year")
        seasons = entry.get("seasons", [])
        for season in ["fall", "summer", "spring", "winter"]:
            if season not in seasons or call_count >= max_seasons:
                continue
            page = 1
            while True:
                items = _fetch_page(
                    f"{base}/seasons/{year}/{season}",
                    {"page": page, "limit": 25},
                )
                if not items:
                    break
                results.extend(items)
                print(f"    {year}/{season} trang {page} — +{len(items)} (tổng: {len(results)})")
                time.sleep(1)
                if len(items) < 25:
                    break
                page += 1
            call_count += 1

    print(f"  [Jikan] Fetch xong {call_count} seasons, tổng: {len(results)} anime.")
    return results


def fetch_anime_by_type(anime_type: str, pages: int = 20) -> list[dict]:
    base = _get_base()
    results = []
    print(f"  [Jikan] Bắt đầu fetch {pages} trang anime type={anime_type}...")
    for page in range(1, pages + 1):
        items = _fetch_page(
            f"{base}/anime",
            {"type": anime_type, "page": page, "limit": 25},
        )
        if not items:
            print(f"    Trang {page:>2} — không còn dữ liệu, dừng sớm.")
            break
        results.extend(items)
        print(f"    Trang {page:>2}/{pages} — +{len(items)} anime (tổng: {len(results)})")
        time.sleep(1)
    return results
