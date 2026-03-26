"""
HybridRec — API Survey Test Script
Mục đích: Xác minh kết nối và kiểm tra các endpoint chính của TMDB và Jikan API.
Chạy: python test.py
"""

import os
import time
import requests
from dotenv import load_dotenv

load_dotenv()

TMDB_TOKEN = os.getenv("TMDB_READ_ACCESS_TOKEN")
JIKAN_BASE = os.getenv("JIKAN_API_BASE_URL", "https://api.jikan.moe/v4")
TMDB_BASE = "https://api.themoviedb.org/3"

TMDB_HEADERS = {
    "accept": "application/json",
    "Authorization": f"Bearer {TMDB_TOKEN}",
}

PASS = "✅ PASS"
FAIL = "❌ FAIL"


def check(label: str, response: requests.Response, key: str | None = None) -> bool:
    ok = response.status_code == 200
    if ok and key:
        ok = key in response.json()
    status = PASS if ok else FAIL
    print(f"  {status}  {label}  [{response.status_code}]")
    if not ok:
        print(f"         Response: {response.text[:200]}")
    return ok


# ─────────────────────────────────────────────────────────────
# TMDB API Tests
# ─────────────────────────────────────────────────────────────
print("\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
print("  TMDB API")
print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")

if not TMDB_TOKEN:
    print(f"  {FAIL}  TMDB_READ_ACCESS_TOKEN chưa được cấu hình trong .env")
else:
    # 1. Discover movies
    r = requests.get(f"{TMDB_BASE}/discover/movie", headers=TMDB_HEADERS,
                     params={"language": "en-US", "page": 1}, timeout=10)
    ok1 = check("GET /discover/movie", r, "results")
    if ok1:
        first_id = r.json()["results"][0]["id"]
        print(f"         Tổng trang: {r.json().get('total_pages')}  |  Phim đầu: {r.json()['results'][0].get('title')}")

    # 2. Movie detail
    r = requests.get(f"{TMDB_BASE}/movie/{first_id}", headers=TMDB_HEADERS,
                     params={"language": "en-US"}, timeout=10)
    ok2 = check(f"GET /movie/{first_id}", r, "overview")
    if ok2:
        d = r.json()
        print(f"         Title: {d.get('title')}  |  Runtime: {d.get('runtime')} min")

    # 3. Movie credits
    r = requests.get(f"{TMDB_BASE}/movie/{first_id}/credits", headers=TMDB_HEADERS, timeout=10)
    ok3 = check(f"GET /movie/{first_id}/credits", r, "crew")
    if ok3:
        directors = [p["name"] for p in r.json().get("crew", []) if p.get("job") == "Director"]
        print(f"         Đạo diễn: {directors[:2]}")

    # 4. Genre list
    r = requests.get(f"{TMDB_BASE}/genre/movie/list", headers=TMDB_HEADERS,
                     params={"language": "en"}, timeout=10)
    ok4 = check("GET /genre/movie/list", r, "genres")
    if ok4:
        print(f"         Số thể loại: {len(r.json()['genres'])}")


# ─────────────────────────────────────────────────────────────
# Jikan API Tests  (delay 0.4s giữa requests để tránh 429)
# ─────────────────────────────────────────────────────────────
print("\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
print("  Jikan API (MyAnimeList)")
print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")

# 1. Anime list
r = requests.get(f"{JIKAN_BASE}/anime", params={"page": 1, "limit": 5}, timeout=10)
ok5 = check("GET /anime", r, "data")
if ok5:
    first_mal_id = r.json()["data"][0]["mal_id"]
    print(f"         Anime đầu: {r.json()['data'][0].get('title')}  |  MAL ID: {first_mal_id}")
time.sleep(0.4)

# 2. Anime detail
r = requests.get(f"{JIKAN_BASE}/anime/{first_mal_id}", timeout=10)
ok6 = check(f"GET /anime/{first_mal_id}", r, "data")
if ok6:
    d = r.json()["data"]
    print(f"         Episodes: {d.get('episodes')}  |  Score: {d.get('score')}")
time.sleep(0.4)

# 3. Anime reviews
r = requests.get(f"{JIKAN_BASE}/anime/{first_mal_id}/reviews", params={"page": 1}, timeout=10)
ok7 = check(f"GET /anime/{first_mal_id}/reviews", r, "data")
if ok7:
    reviews = r.json()["data"]
    print(f"         Số review trang 1: {len(reviews)}"
          + (f"  |  User đầu: {reviews[0]['user']['username']}" if reviews else ""))
time.sleep(0.4)

# 4. Anime genres
r = requests.get(f"{JIKAN_BASE}/genres/anime", timeout=10)
ok8 = check("GET /genres/anime", r, "data")
if ok8:
    print(f"         Số thể loại anime: {len(r.json()['data'])}")

# ─────────────────────────────────────────────────────────────
# Tổng kết
# ─────────────────────────────────────────────────────────────
results = [ok1, ok2, ok3, ok4, ok5, ok6, ok7, ok8]
passed = sum(results)
total = len(results)
print(f"\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
print(f"  Kết quả: {passed}/{total} endpoint hoạt động")
if passed == total:
    print("  Tất cả endpoint sẵn sàng — ETL pipeline có thể triển khai.")
else:
    print("  Kiểm tra lại các endpoint bị lỗi trước khi triển khai ETL.")
print("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n")
