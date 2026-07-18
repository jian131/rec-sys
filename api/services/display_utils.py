from __future__ import annotations

import json
import re
import unicodedata
from typing import Any


TMDB_GENRE_MAP = {
    12: "Phiêu lưu",
    14: "Giả tưởng",
    16: "Hoạt hình",
    18: "Chính kịch",
    27: "Kinh dị",
    28: "Hành động",
    35: "Hài",
    36: "Lịch sử",
    37: "Viễn Tây",
    53: "Giật gân",
    80: "Tội phạm",
    99: "Tài liệu",
    878: "Khoa học viễn tưởng",
    9648: "Bí ẩn",
    10402: "Âm nhạc",
    10749: "Lãng mạn",
    10751: "Gia đình",
    10752: "Chiến tranh",
    10759: "Hành động & Phiêu lưu",
    10762: "Thiếu nhi",
    10763: "Tin tức",
    10764: "Truyền hình thực tế",
    10765: "Khoa học viễn tưởng & Giả tưởng",
    10766: "Soap opera",
    10767: "Talk show",
    10768: "Chiến tranh & Chính trị",
    10770: "Phim truyền hình",
}


EN_GENRE_MAP = {
    "Action": "Hành động",
    "Adventure": "Phiêu lưu",
    "Award Winning": "Đoạt giải",
    "Comedy": "Hài",
    "Crime": "Tội phạm",
    "Documentary": "Tài liệu",
    "Drama": "Chính kịch",
    "Ecchi": "Ecchi",
    "Family": "Gia đình",
    "Fantasy": "Giả tưởng",
    "Girls Love": "Girls Love",
    "Gourmet": "Ẩm thực",
    "Horror": "Kinh dị",
    "Mystery": "Bí ẩn",
    "Romance": "Lãng mạn",
    "Sci-Fi": "Khoa học viễn tưởng",
    "Science Fiction": "Khoa học viễn tưởng",
    "Slice of Life": "Đời thường",
    "Sports": "Thể thao",
    "Supernatural": "Siêu nhiên",
    "Suspense": "Hồi hộp",
    "Thriller": "Giật gân",
    "War": "Chiến tranh",
}


TITLE_TYPE_LABELS = {
    "ANIME": "Anime",
    "MOVIE": "Phim",
    "TV_SHOW": "Phim bộ / TV Series",
}


def format_title_type(value: str | None) -> str:
    if value is None or str(value).strip() == "":
        return "Không rõ"
    raw = str(value).strip()
    return TITLE_TYPE_LABELS.get(raw.upper(), "Không rõ")


def _format_genre_token(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return TMDB_GENRE_MAP.get(value, f"Genre {value}")
    text = str(value).strip()
    if not text:
        return ""
    if re.fullmatch(r"\d+", text):
        genre_id = int(text)
        return TMDB_GENRE_MAP.get(genre_id, "Thể loại khác")
    return EN_GENRE_MAP.get(text, text)


def _normalise_genre_input(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        return list(value.values())
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return [int(value)]

    text_value = str(value).strip()
    if not text_value:
        return []

    try:
        parsed = json.loads(text_value)
    except json.JSONDecodeError:
        parsed = None
    if isinstance(parsed, list):
        return parsed
    if isinstance(parsed, dict):
        return list(parsed.values())
    if isinstance(parsed, (int, float)) and not isinstance(parsed, bool):
        return [int(parsed)]

    if "," in text_value:
        return [part.strip() for part in text_value.split(",")]
    return [text_value]


def format_genres(value: Any) -> str:
    tokens = [_format_genre_token(item) for item in _normalise_genre_input(value)]
    cleaned: list[str] = []
    seen: set[str] = set()
    for token in tokens:
        if token and token not in seen:
            cleaned.append(token)
            seen.add(token)
    return ", ".join(cleaned)


def format_reason(value: str | None, rated_count: int | None = None) -> str:
    if not value:
        return ""
    text = str(value).strip()
    match = re.search(r"based_on=(\d+)_rated_titles", text)
    lower = text.lower()
    if "cold_start_content_profile" in text:
        count = int(match.group(1)) if match else rated_count
        if count is not None:
            return f"Gợi ý dựa trên {count} nội dung bạn vừa đánh giá cao."
        return "Gợi ý dựa trên các nội dung bạn vừa đánh giá cao."
    if "known user" in lower and "user_domain=anime" in lower:
        return "Gợi ý dựa trên lịch sử đánh giá anime của người dùng."
    if "known user" in lower and "user_domain=movie" in lower:
        return "Gợi ý dựa trên lịch sử đánh giá phim của người dùng."
    if "similar to seed" in lower:
        return "Nội dung này giống với nội dung gốc về thể loại và mô tả."
    if text == "domain_router" or "domain_router" in lower:
        return "Gợi ý cá nhân hóa dựa trên lịch sử đánh giá phù hợp với miền nội dung."
    if text == "content_engine" or "content" in lower:
        return "Gợi ý dựa trên độ tương đồng nội dung."
    return "Gợi ý từ mô hình lai kết hợp lịch sử đánh giá và thông tin nội dung."


def format_score(score: Any) -> str:
    if score is None or score == "":
        return ""
    try:
        value = float(score)
    except (TypeError, ValueError):
        return ""
    if 0.0 <= value <= 1.0:
        return f"Mức phù hợp: {value * 100:.1f}%"
    return f"Mức phù hợp: {value:.1f}/10"


def _strip_accents(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def normalize_title_for_display(title: str | None) -> str:
    if not title:
        return ""
    text = unicodedata.normalize("NFKC", str(title))
    text = _strip_accents(text).lower()
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\b(the|a|an)\b", " ", text)
    text = re.sub(r"\bmovie\b", " movie ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


INSTALLMENT_PATTERN = re.compile(
    r"\b("
    r"season|s\d+|2nd|3rd|4th|5th|movie|ova|ona|special|recap|part|final|"
    r"the last|junior high|after story|cour|chapter|episode|\d+"
    r")\b",
    re.IGNORECASE,
)


def is_distinct_installment(title: str | None) -> bool:
    if not title:
        return False
    return bool(INSTALLMENT_PATTERN.search(str(title)))


def _item_quality_score(item: dict[str, Any]) -> tuple[int, int, float]:
    title_type = str(item.get("title_type") or "").upper()
    type_rank = {"ANIME": 3, "MOVIE": 2, "TV_SHOW": 1}.get(title_type, 0)
    has_description = int(bool(item.get("description_vi") or item.get("synopsis")))
    popularity = float(item.get("popularity_score") or item.get("score") or 0.0)
    return type_rank, has_description, popularity


def dedupe_display_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    kept: dict[str, dict[str, Any]] = {}
    passthrough: list[dict[str, Any]] = []
    for item in items:
        title = str(item.get("title") or item.get("primary_title") or "")
        key = normalize_title_for_display(title)
        if not key or is_distinct_installment(title):
            passthrough.append(item)
            continue
        current = kept.get(key)
        if current is None or _item_quality_score(item) > _item_quality_score(current):
            kept[key] = item
    result: list[dict[str, Any]] = []
    emitted_keys: set[str] = set()
    for item in items:
        title = str(item.get("title") or item.get("primary_title") or "")
        key = normalize_title_for_display(title)
        if not key or is_distinct_installment(title):
            result.append(item)
            continue
        if key in emitted_keys:
            continue
        result.append(kept[key])
        emitted_keys.add(key)
    return result
