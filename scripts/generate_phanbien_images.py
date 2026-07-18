from __future__ import annotations

import json
import textwrap
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "docs" / "phan_bien_assets" / "generated_images"
DIAGRAM_DIR = OUT_DIR / "diagrams"
CODE_DIR = OUT_DIR / "code_screenshots"
REPORT_PATH = OUT_DIR / "README_generated_assets.md"

WIDTH = 1920
HEIGHT = 1080

BG = "#f8fafc"
CARD = "#ffffff"
TEXT = "#111827"
MUTED = "#475569"
BLUE = "#2563eb"
BLUE_LIGHT = "#dbeafe"
GREEN = "#16a34a"
GREEN_LIGHT = "#dcfce7"
ORANGE = "#ea580c"
ORANGE_LIGHT = "#ffedd5"
PURPLE = "#7c3aed"
PURPLE_LIGHT = "#ede9fe"
GRAY = "#e5e7eb"
YELLOW = "#fef3c7"
RED = "#dc2626"
RED_LIGHT = "#fee2e2"
CODE_BG = "#0f172a"
CODE_PANEL = "#111827"
CODE_TEXT = "#e5e7eb"
CODE_LINE_NO = "#94a3b8"
CODE_HILITE = "#facc15"


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    candidates = []
    if bold:
        candidates.extend(
            [
                Path("C:/Windows/Fonts/arialbd.ttf"),
                Path("C:/Windows/Fonts/calibrib.ttf"),
                Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
            ]
        )
    candidates.extend(
        [
            Path("C:/Windows/Fonts/arial.ttf"),
            Path("C:/Windows/Fonts/calibri.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        ]
    )
    for path in candidates:
        if path.exists():
            return ImageFont.truetype(str(path), size=size)
    return ImageFont.load_default()


FONT_TITLE = font(48, True)
FONT_H2 = font(34, True)
FONT_BODY = font(26)
FONT_BODY_BOLD = font(26, True)
FONT_SMALL = font(20)
FONT_SMALL_BOLD = font(20, True)
FONT_CODE = font(21)
FONT_CODE_BOLD = font(21, True)


def ensure_dirs() -> None:
    DIAGRAM_DIR.mkdir(parents=True, exist_ok=True)
    CODE_DIR.mkdir(parents=True, exist_ok=True)


def new_canvas(title: str, subtitle: str | None = None) -> tuple[Image.Image, ImageDraw.ImageDraw]:
    image = Image.new("RGB", (WIDTH, HEIGHT), BG)
    draw = ImageDraw.Draw(image)
    draw.text((70, 50), title, fill=TEXT, font=FONT_TITLE)
    if subtitle:
        draw.text((72, 112), subtitle, fill=MUTED, font=FONT_BODY)
    return image, draw


def rounded(draw: ImageDraw.ImageDraw, box, fill=CARD, outline=GRAY, radius=24, width=2) -> None:
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def center_text(
    draw: ImageDraw.ImageDraw,
    box,
    text: str,
    fill=TEXT,
    fnt=FONT_BODY_BOLD,
    spacing: int = 8,
) -> None:
    x1, y1, x2, y2 = box
    max_width = x2 - x1 - 32
    lines = []
    for raw in text.split("\n"):
        wrapped = textwrap.wrap(raw, width=max(8, int(max_width / 16))) or [""]
        lines.extend(wrapped)
    line_heights = [draw.textbbox((0, 0), line, font=fnt)[3] for line in lines]
    total_h = sum(line_heights) + spacing * (len(lines) - 1)
    y = y1 + (y2 - y1 - total_h) / 2
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=fnt)
        x = x1 + (x2 - x1 - (bbox[2] - bbox[0])) / 2
        draw.text((x, y), line, fill=fill, font=fnt)
        y += (bbox[3] - bbox[1]) + spacing


def label(draw: ImageDraw.ImageDraw, xy, text: str, fill=MUTED, fnt=FONT_SMALL) -> None:
    draw.text(xy, text, fill=fill, font=fnt)


def arrow(draw: ImageDraw.ImageDraw, start, end, fill=BLUE, width=5) -> None:
    draw.line([start, end], fill=fill, width=width)
    sx, sy = start
    ex, ey = end
    if abs(ex - sx) >= abs(ey - sy):
        direction = 1 if ex >= sx else -1
        pts = [(ex, ey), (ex - 18 * direction, ey - 10), (ex - 18 * direction, ey + 10)]
    else:
        direction = 1 if ey >= sy else -1
        pts = [(ex, ey), (ex - 10, ey - 18 * direction), (ex + 10, ey - 18 * direction)]
    draw.polygon(pts, fill=fill)


def draw_footer(draw: ImageDraw.ImageDraw, text: str) -> None:
    draw.text((70, 1025), text, fill=MUTED, font=FONT_SMALL)


def save(image: Image.Image, path: Path) -> None:
    image.save(path, "PNG", optimize=True)


def diagram_01() -> Path:
    image, draw = new_canvas(
        "Slide 1 - End-to-end Pipeline",
        "Luồng end-to-end của hệ thống HybridRec",
    )
    boxes = [
        ("TMDB / Jikan\nMAL / ML-25M", "#e0f2fe", "#0284c7"),
        ("ETL", BLUE_LIGHT, BLUE),
        ("PostgreSQL\nStar Schema", GREEN_LIGHT, GREEN),
        ("SVD theo domain\n+ TF-IDF", PURPLE_LIGHT, PURPLE),
        ("Hybrid Domain\nRouter", ORANGE_LIGHT, ORANGE),
        ("FastAPI", "#f1f5f9", "#334155"),
        ("Streamlit\nDemo", RED_LIGHT, RED),
    ]
    y = 420
    w = 220
    h = 150
    gap = 30
    x = 55
    coords = []
    for text, fill, outline in boxes:
        box = (x, y, x + w, y + h)
        rounded(draw, box, fill=fill, outline=outline)
        center_text(draw, box, text)
        coords.append(box)
        x += w + gap
    for left, right in zip(coords, coords[1:]):
        arrow(draw, (left[2] + 4, y + h // 2), (right[0] - 8, y + h // 2))
    draw_footer(draw, "Nguồn đối chiếu: README.md, docker-compose.yml, api/main.py")
    path = DIAGRAM_DIR / "slide01_end_to_end_pipeline.png"
    save(image, path)
    return path


def diagram_02() -> Path:
    image, draw = new_canvas("Slide 2 - Dữ liệu và chuẩn hóa", "4 nguồn dữ liệu được đưa về một chuẩn chung trước khi train")
    sources = [
        ("TMDB API", "metadata movie/TV"),
        ("Jikan/MAL API", "metadata anime"),
        ("MAL ratings", "rating anime 1-10; bỏ -1"),
        ("MovieLens-25M", "rating 0.5-5.0; x2 -> 1-10"),
    ]
    x = 90
    for i, (name, desc) in enumerate(sources):
        y = 190 + i * 150
        rounded(draw, (x, y, x + 380, y + 105), fill=CARD, outline=BLUE)
        draw.text((x + 26, y + 20), name, fill=TEXT, font=FONT_BODY_BOLD)
        draw.text((x + 26, y + 60), desc, fill=MUTED, font=FONT_SMALL)
        arrow(draw, (x + 385, y + 52), (690, 470))
    rounded(draw, (720, 385, 1120, 560), fill=BLUE_LIGHT, outline=BLUE)
    center_text(draw, (720, 385, 1120, 560), "ETL Normalize")
    rounded(draw, (1290, 310, 1660, 430), fill=GREEN_LIGHT, outline=GREEN)
    center_text(draw, (1290, 310, 1660, 430), "dim_titles")
    rounded(draw, (1290, 530, 1660, 650), fill=GREEN_LIGHT, outline=GREEN)
    center_text(draw, (1290, 530, 1660, 650), "fact_ratings")
    arrow(draw, (1125, 455), (1280, 370), fill=GREEN)
    arrow(draw, (1125, 490), (1280, 590), fill=GREEN)
    notes = [
        "MAL user -> mal_user_*",
        "MovieLens user -> ml25m_user_*",
        "movieId -> tmdbId -> dim_titles.source_id -> title_id",
    ]
    for i, note in enumerate(notes):
        rounded(draw, (650, 700 + i * 70, 1560, 750 + i * 70), fill="#fff7ed", outline=ORANGE)
        draw.text((680, 710 + i * 70), note, fill=TEXT, font=FONT_BODY)
    draw_footer(draw, "Không sinh dữ liệu giả: nội dung bám theo etl/load_ratings.py và etl/load_movielens25m_existing_movies.py")
    path = DIAGRAM_DIR / "slide02_data_normalization.png"
    save(image, path)
    return path


def diagram_03() -> Path:
    image, draw = new_canvas("Slide 3 - PostgreSQL Star Schema", "fact_ratings là user-item matrix dạng bảng")
    fact = (710, 390, 1210, 640)
    rounded(draw, fact, fill=BLUE_LIGHT, outline=BLUE, width=4)
    center_text(draw, fact, "fact_ratings\n\nuser_id\ntitle_id\nrating_score\nrated_at", fnt=FONT_BODY_BOLD)
    dims = {
        "dim_users": (760, 170, 1160, 280),
        "dim_titles": (180, 460, 580, 570),
        "dim_dates": (1340, 460, 1740, 570),
    }
    for name, box in dims.items():
        rounded(draw, box, fill=CARD, outline=GREEN, width=3)
        center_text(draw, box, name)
    arrow(draw, (960, 285), (960, 385), fill=GREEN)
    arrow(draw, (585, 515), (705, 515), fill=GREEN)
    arrow(draw, (1335, 515), (1215, 515), fill=GREEN)
    rounded(draw, (420, 780, 1500, 860), fill=YELLOW, outline=ORANGE)
    center_text(draw, (420, 780, 1500, 860), "fact_ratings lưu mỗi rating thành một record: user - title - score")
    draw_footer(draw, "Nguồn: db/schema.sql")
    path = DIAGRAM_DIR / "slide03_star_schema.png"
    save(image, path)
    return path


def diagram_04() -> Path:
    image, draw = new_canvas("Slide 4 - Collaborative Filtering bằng SVD", "Train 2 SVD riêng theo domain")
    rounded(draw, (140, 220, 860, 720), fill="#fff7ed", outline=ORANGE, width=4)
    rounded(draw, (1060, 220, 1780, 720), fill="#eff6ff", outline=BLUE, width=4)
    draw.text((390, 260), "Anime domain", fill=TEXT, font=FONT_H2)
    draw.text((1310, 260), "Movie domain", fill=TEXT, font=FONT_H2)
    center_text(draw, (210, 340, 790, 500), "mal_user_* + ANIME\n->\nsvd_anime.pkl")
    center_text(draw, (1130, 340, 1710, 500), "ml25m_user_* + MOVIE\n->\nsvd_movie.pkl")
    rounded(draw, (520, 800, 1400, 930), fill=CARD, outline=PURPLE, width=3)
    center_text(draw, (520, 800, 1400, 930), "rating_scale=1-10   train/test=80/20\nn_factors=80   n_epochs=80", fnt=FONT_BODY_BOLD)
    draw_footer(draw, "Nguồn: models/train_domain_svds.py")
    path = DIAGRAM_DIR / "slide04_svd_domain_models.png"
    save(image, path)
    return path


def diagram_05() -> Path:
    image, draw = new_canvas("Slide 5 - TF-IDF + Cosine Similarity", "Content-Based Filtering dùng metadata")
    steps = [
        "primary_title\n+ genres\n+ synopsis",
        "content_text",
        "TF-IDF\nVectorizer",
        "cosine\nsimilarity",
        "Top-N title\ntương tự",
    ]
    y = 330
    x = 130
    boxes = []
    for step in steps:
        box = (x, y, x + 270, y + 150)
        rounded(draw, box, fill=CARD, outline=BLUE, width=3)
        center_text(draw, box, step)
        boxes.append(box)
        x += 340
    for a, b in zip(boxes, boxes[1:]):
        arrow(draw, (a[2] + 5, y + 75), (b[0] - 10, y + 75))
    vector_box = (540, 625, 1380, 810)
    rounded(draw, vector_box, fill=PURPLE_LIGHT, outline=PURPLE, width=3)
    title = "Minh họa vector TF-IDF"
    title_box = draw.textbbox((0, 0), title, font=FONT_BODY_BOLD)
    draw.text((960 - (title_box[2] - title_box[0]) / 2, 650), title, fill=TEXT, font=FONT_BODY_BOLD)

    base_y = 770
    bar_heights = [48, 78, 36, 96, 62, 32, 72]
    bar_w = 34
    bar_gap = 30
    total_bar_w = len(bar_heights) * bar_w + (len(bar_heights) - 1) * bar_gap
    start_x = 770 - total_bar_w / 2
    for i, h in enumerate(bar_heights):
        x0 = int(start_x + i * (bar_w + bar_gap))
        draw.rectangle((x0, base_y - h, x0 + bar_w, base_y), fill=PURPLE)

    vector_label = "[0.12, 0.48, 0.08, ...]"
    draw.text((990, 735), vector_label, fill=MUTED, font=FONT_SMALL_BOLD)

    sentinel_box = (350, 870, 1570, 950)
    rounded(draw, sentinel_box, fill=RED_LIGHT, outline=RED)
    center_text(
        draw,
        sentinel_box,
        "Có lọc sentinel: Not available due to source API error",
        fnt=FONT_BODY_BOLD,
    )
    draw_footer(draw, "Nguồn: models/content_engine.py")
    path = DIAGRAM_DIR / "slide05_tfidf_cosine_flow.png"
    save(image, path)
    return path


def diagram_06() -> Path:
    image, draw = new_canvas("Slide 6 - Hybrid Domain Router", "Chọn domain đúng và kết hợp điểm")
    inputs = [
        "mal_user_* -> Anime",
        "ml25m_user_* -> Movie",
        "title_type=ANIME -> Anime",
        "title_type=MOVIE -> Movie",
    ]
    for i, item in enumerate(inputs):
        y = 210 + i * 110
        rounded(draw, (90, y, 520, y + 75), fill=CARD, outline=BLUE)
        center_text(draw, (90, y, 520, y + 75), item, fnt=FONT_SMALL_BOLD)
        arrow(draw, (525, y + 38), (760, 475))
    rounded(draw, (780, 385, 1140, 565), fill=PURPLE_LIGHT, outline=PURPLE, width=4)
    center_text(draw, (780, 385, 1140, 565), "Hybrid\nDomain Router", fnt=FONT_H2)
    outputs = [
        ("Anime SVD", "#fff7ed", ORANGE),
        ("Movie SVD", "#eff6ff", BLUE),
        ("Content score", "#ecfdf5", GREEN),
    ]
    for i, (text, fill, outline) in enumerate(outputs):
        y = 260 + i * 140
        rounded(draw, (1350, y, 1750, y + 90), fill=fill, outline=outline)
        center_text(draw, (1350, y, 1750, y + 90), text)
        arrow(draw, (1145, 475), (1340, y + 45), fill=outline)
    rounded(draw, (440, 800, 1480, 910), fill=YELLOW, outline=ORANGE, width=3)
    center_text(draw, (440, 800, 1480, 910), "score = 0.7 x svd_score + 0.3 x content_score", fnt=FONT_H2)
    draw_footer(draw, "Nguồn: models/domain_router_recommender.py")
    path = DIAGRAM_DIR / "slide06_hybrid_router.png"
    save(image, path)
    return path


def diagram_07() -> Path:
    image, draw = new_canvas("Slide 7 - Streamlit Demo Flow", "6 tab thật và luồng gọi backend")
    tabs = [
        "Tổng quan",
        "Người dùng mới",
        "Gợi ý cá nhân",
        "Nội dung tương tự",
        "Tìm kiếm",
        "Đánh giá mô hình",
    ]
    for i, tab in enumerate(tabs):
        col = i % 3
        row = i // 3
        x = 120 + col * 560
        y = 230 + row * 150
        rounded(draw, (x, y, x + 430, y + 95), fill=CARD, outline=BLUE)
        draw.text((x + 24, y + 27), f"{i + 1}. {tab}", fill=TEXT, font=FONT_BODY_BOLD)
    flow = ["Streamlit", "FastAPI", "Service / Model / DB", "JSON", "Streamlit"]
    y = 760
    x = 150
    boxes = []
    for item in flow:
        box = (x, y, x + 300, y + 90)
        rounded(draw, box, fill=GREEN_LIGHT if item == "JSON" else BLUE_LIGHT, outline=GREEN if item == "JSON" else BLUE)
        center_text(draw, box, item, fnt=FONT_SMALL_BOLD)
        boxes.append(box)
        x += 350
    for a, b in zip(boxes, boxes[1:]):
        arrow(draw, (a[2] + 5, y + 45), (b[0] - 10, y + 45))
    draw_footer(draw, "Không giả dashboard: đây là infographic mô tả app/streamlit_app.py và api/main.py")
    path = DIAGRAM_DIR / "slide07_streamlit_tabs_flow.png"
    save(image, path)
    return path


def diagram_08() -> Path:
    image, draw = new_canvas("Slide 8 - Safe DB Demo Flow", "Demo INSERT không làm bẩn database")
    steps = ["BEGIN", "Chọn title chưa rating", "INSERT rating 10.0", "Chụp INSERT 0 1", "ROLLBACK"]
    x = 120
    y = 440
    boxes = []
    for step in steps:
        box = (x, y, x + 300, y + 115)
        fill = RED_LIGHT if step == "ROLLBACK" else CARD
        outline = RED if step == "ROLLBACK" else BLUE
        rounded(draw, box, fill=fill, outline=outline, width=3)
        center_text(draw, box, step)
        boxes.append(box)
        x += 350
    for a, b in zip(boxes, boxes[1:]):
        arrow(draw, (a[2] + 5, y + 58), (b[0] - 10, y + 58))
    rounded(draw, (390, 720, 1530, 850), fill=YELLOW, outline=ORANGE)
    center_text(draw, (390, 720, 1530, 850), "ROLLBACK để demo không làm bẩn DB\nSVD cần retrain để học rating mới")
    draw_footer(draw, "Không giả pgAdmin: ảnh pgAdmin thật cần chụp thủ công khi demo")
    path = DIAGRAM_DIR / "slide08_safe_db_demo_flow.png"
    save(image, path)
    return path


def diagram_09() -> Path:
    image, draw = new_canvas("Slide 9 - Onboarding Real-time", "Phản hồi ngay trong session, không ghi DB")
    left = (130, 320, 620, 580)
    mid = (730, 320, 1190, 580)
    right = (1300, 320, 1790, 580)
    rounded(draw, left, fill=CARD, outline=BLUE, width=3)
    rounded(draw, mid, fill=PURPLE_LIGHT, outline=PURPLE, width=3)
    rounded(draw, right, fill=GREEN_LIGHT, outline=GREEN, width=3)
    center_text(draw, left, "Input rating tạm\ntrong session")
    center_text(draw, mid, "Content profile\n+ TF-IDF similarity")
    center_text(draw, right, "Recommendation\nđổi ngay")
    arrow(draw, (625, 450), (720, 450))
    arrow(draw, (1195, 450), (1290, 450))
    rounded(draw, (420, 720, 1500, 830), fill=YELLOW, outline=ORANGE)
    center_text(draw, (420, 720, 1500, 830), "onboarding_score = 0.85 x content_score + 0.15 x popularity_norm")
    draw_footer(draw, "Nguồn: api/services/recommender_service.py")
    path = DIAGRAM_DIR / "slide09_onboarding_realtime.png"
    save(image, path)
    return path


def read_metrics() -> list[dict]:
    path = ROOT / "models" / "evaluation_domain_router_results.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for cohort in data["cohorts"]:
        svd = next(item for item in cohort["methods"] if item["method"] == "SVD Only")
        best = next(item for item in cohort["methods"] if item["method"] == "Hybrid alpha=0.7")
        rows.append(
            {
                "label": cohort["label"],
                "rmse": float(svd["rmse"]),
                "mae": float(svd["mae"]),
                "p10": float(best["precision_at_10"]),
                "coverage": float(best["coverage"]),
            }
        )
    return rows


def diagram_10() -> Path:
    image, draw = new_canvas("Slide 10 - Stable Domain-Router Metrics", "Nguồn: models/evaluation_domain_router_results.json")
    rows = read_metrics()
    x_positions = [110, 680, 1250]
    colors = [(ORANGE_LIGHT, ORANGE), (BLUE_LIGHT, BLUE), (GREEN_LIGHT, GREEN)]
    for row, x, (fill, outline) in zip(rows, x_positions, colors):
        rounded(draw, (x, 240, x + 520, 760), fill=fill, outline=outline, width=4)
        draw.text((x + 35, 285), row["label"], fill=TEXT, font=FONT_H2)
        metrics = [
            ("RMSE", f"{row['rmse']:.4f}"),
            ("MAE", f"{row['mae']:.4f}"),
            ("Best Hybrid P@10", f"{row['p10']:.4f}"),
            ("Coverage", f"{row['coverage'] * 100:.2f}%"),
        ]
        y = 370
        for name, value in metrics:
            draw.text((x + 45, y), name, fill=MUTED, font=FONT_BODY)
            draw.text((x + 330, y - 4), value, fill=TEXT, font=FONT_BODY_BOLD)
            y += 80
    rounded(draw, (390, 840, 1530, 930), fill=CARD, outline=GRAY)
    center_text(draw, (390, 840, 1530, 930), "Alpha tốt nhất: 0.7   |   Rating scale: 1-10   |   Train/test split: 80/20", fnt=FONT_BODY_BOLD)
    path = DIAGRAM_DIR / "slide10_metrics_summary.png"
    save(image, path)
    return path


def read_lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").splitlines()


def find_line(lines: list[str], keywords: list[str]) -> int | None:
    exact_keywords = [kw[1:] for kw in keywords if kw.startswith("=")]
    if exact_keywords:
        lowered_exact = [kw.lower() for kw in exact_keywords]
        for i, line in enumerate(lines):
            low = line.lower()
            if all(kw in low for kw in lowered_exact):
                return i + 1
        return None

    lowered = [kw.lower() for kw in keywords]
    for i, line in enumerate(lines):
        low = line.lower()
        if all(kw in low for kw in lowered):
            return i + 1
    for i, line in enumerate(lines):
        low = line.lower()
        if any(kw in low for kw in lowered):
            return i + 1
    return None


def segment_around(lines: list[str], anchor: int, before: int, after: int) -> tuple[int, int, list[str]]:
    start = max(1, anchor - before)
    end = min(len(lines), anchor + after)
    return start, end, lines[start - 1 : end]


@dataclass
class SegmentSpec:
    label: str
    keywords: list[str]
    before: int = 8
    after: int = 12


@dataclass
class CodeSpec:
    filename: str
    source: Path
    segments: list[SegmentSpec]
    highlight: list[str]
    caption: str
    output: str


def draw_code_panel(
    draw: ImageDraw.ImageDraw,
    box,
    title: str,
    lines: list[str],
    start_line: int,
    highlight: list[str],
    max_lines: int,
) -> None:
    x1, y1, x2, y2 = box
    rounded(draw, box, fill=CODE_PANEL, outline="#334155", radius=18)
    draw.text((x1 + 20, y1 + 14), title, fill="#f8fafc", font=FONT_SMALL_BOLD)
    y = y1 + 44
    line_h = 23
    visible = lines[:max_lines]
    for offset, line in enumerate(visible):
        line_no = start_line + offset
        low = line.lower()
        is_hi = any(token.lower() in low for token in highlight)
        if is_hi:
            draw.rectangle((x1 + 14, y - 2, x2 - 14, y + line_h - 2), fill="#423d16")
        draw.text((x1 + 20, y), f"{line_no:>4}", fill=CODE_LINE_NO, font=FONT_CODE)
        clipped = line.expandtabs(4)
        if len(clipped) > 118:
            clipped = clipped[:115] + "..."
        draw.text((x1 + 92, y), clipped, fill=CODE_HILITE if is_hi else CODE_TEXT, font=FONT_CODE_BOLD if is_hi else FONT_CODE)
        y += line_h
        if y > y2 - 22:
            break


def render_code_screenshot(spec: CodeSpec) -> tuple[Path, list[dict]]:
    lines = read_lines(spec.source)
    image = Image.new("RGB", (WIDTH, HEIGHT), CODE_BG)
    draw = ImageDraw.Draw(image)
    draw.text((60, 40), spec.filename, fill="#f8fafc", font=FONT_TITLE)
    draw.text((62, 100), spec.caption, fill="#cbd5e1", font=FONT_BODY)

    found = []
    panels = []
    for seg in spec.segments:
        anchor = find_line(lines, seg.keywords)
        if anchor is None:
            found.append(
                {
                    "label": seg.label,
                    "status": "NEEDS_MANUAL_REVIEW",
                    "start": None,
                    "end": None,
                    "keywords": seg.keywords,
                }
            )
            continue
        start, end, snippet = segment_around(lines, anchor, seg.before, seg.after)
        panels.append((seg.label, start, end, snippet))
        found.append(
            {
                "label": seg.label,
                "status": "OK",
                "start": start,
                "end": end,
                "keywords": seg.keywords,
            }
        )

    if not panels:
        rounded(draw, (140, 360, 1780, 620), fill="#3f1d1d", outline=RED)
        center_text(draw, (140, 360, 1780, 620), "NEEDS_MANUAL_REVIEW\nKhông tìm thấy keyword trong file thật", fill="#fee2e2")
    else:
        n = len(panels)
        top = 170
        bottom = 980
        gap = 22
        panel_h = int((bottom - top - gap * (n - 1)) / n)
        for i, (label_text, start, _end, snippet) in enumerate(panels):
            y1 = top + i * (panel_h + gap)
            draw_code_panel(
                draw,
                (50, y1, 1870, y1 + panel_h),
                label_text,
                snippet,
                start,
                spec.highlight,
                max_lines=max(5, int((panel_h - 70) / 25)),
            )

    path = CODE_DIR / spec.output
    save(image, path)
    return path, found


def render_metrics_source() -> tuple[Path, list[dict]]:
    rows = read_metrics()
    image = Image.new("RGB", (WIDTH, HEIGHT), CODE_BG)
    draw = ImageDraw.Draw(image)
    draw.text((60, 40), "models/evaluation_domain_router_results.json", fill="#f8fafc", font=FONT_TITLE)
    draw.text((62, 100), "Nguồn metric stable domain-router summary dùng cho slide kết quả.", fill="#cbd5e1", font=FONT_BODY)

    headers = ["Cohort", "RMSE", "MAE", "Best Hybrid P@10", "Coverage"]
    x = [120, 700, 940, 1180, 1540]
    y = 240
    for i, h in enumerate(headers):
        draw.text((x[i], y), h, fill=CODE_HILITE, font=FONT_BODY_BOLD)
    y += 70
    for row in rows:
        values = [
            row["label"],
            f"{row['rmse']:.4f}",
            f"{row['mae']:.4f}",
            f"{row['p10']:.4f}",
            f"{row['coverage'] * 100:.2f}%",
        ]
        draw.rectangle((95, y - 12, 1825, y + 48), fill="#111827")
        for i, value in enumerate(values):
            draw.text((x[i], y), value, fill=CODE_TEXT, font=FONT_BODY)
        y += 82

    rounded(draw, (220, 710, 1700, 840), fill="#423d16", outline=CODE_HILITE)
    center_text(
        draw,
        (220, 710, 1700, 840),
        "Đọc trực tiếp từ JSON thật\nKhông thêm NDCG@10 / HitRate@10 để tránh trộn metric khác nguồn",
        fill="#fef3c7",
        fnt=FONT_BODY_BOLD,
    )
    path = CODE_DIR / "code_slide10_metrics_source.png"
    save(image, path)
    return path, [
        {
            "label": "stable domain-router metrics table",
            "status": "OK",
            "start": None,
            "end": None,
            "keywords": ["rmse", "mae", "precision_at_10", "coverage"],
        }
    ]


def code_specs() -> list[CodeSpec]:
    return [
        CodeSpec(
            filename="etl/load_ratings.py",
            source=ROOT / "etl" / "load_ratings.py",
            segments=[
                SegmentSpec("Map anime source_id -> title_id", ["source_id::bigint", "anime_id"], 6, 8),
                SegmentSpec("Namespace MAL user", ["mal_user_"], 7, 9),
                SegmentSpec("Bỏ rating -1", ["rating", "-1"], 5, 7),
            ],
            highlight=["mal_user_", "rating\"] != -1", "source_id::bigint", "title_id", "ANIME"],
            caption="Chuẩn hóa MAL ratings: bỏ rating -1, namespace user thành mal_user_*, map anime sang title_id.",
            output="code_slide02_mal_rating_normalization.png",
        ),
        CodeSpec(
            filename="etl/load_movielens25m_existing_movies.py",
            source=ROOT / "etl" / "load_movielens25m_existing_movies.py",
            segments=[
                SegmentSpec("Mapping movieId -> tmdbId -> title_id", ["=mapping = links.merge"], 5, 8),
                SegmentSpec("Namespace MovieLens user", ["=usernames = [f\"ml25m_user_"], 3, 7),
                SegmentSpec("Nhân đôi rating về thang 1-10", ["=rating_score\"] = ratings[\"rating\""], 4, 4),
            ],
            highlight=["tmdb_id_norm", "source_id_norm", "movieId", "ml25m_user_", "* 2.0", "existing_pairs", "rating_score"],
            caption="Chuẩn hóa MovieLens-25M: map movieId qua tmdbId, nhân đôi rating về thang 1-10, namespace user.",
            output="code_slide02_movielens_normalization.png",
        ),
        CodeSpec(
            filename="db/schema.sql",
            source=ROOT / "db" / "schema.sql",
            segments=[SegmentSpec("Star schema: dimensions + fact_ratings", ["fact_ratings"], 36, 10)],
            highlight=["CREATE TABLE", "fact_ratings", "dim_titles", "dim_users", "dim_dates", "REFERENCES", "rating_score"],
            caption="Star schema PostgreSQL: fact_ratings là bảng trung tâm biểu diễn user-item-rating.",
            output="code_slide03_schema_fact_ratings.png",
        ),
        CodeSpec(
            filename="models/train_domain_svds.py",
            source=ROOT / "models" / "train_domain_svds.py",
            segments=[
                SegmentSpec("Train/test split + SVD fit", ["Reader", "rating_scale"], 6, 20),
                SegmentSpec("Default hyperparameters", ["--n-factors"], 3, 10),
            ],
            highlight=["Reader", "rating_scale", "train_test_split", "SVD", "model.fit", "n_factors", "n_epochs", "lr_all", "reg_all"],
            caption="Huấn luyện SVD theo domain với rating scale 1-10 và train/test split 80/20.",
            output="code_slide04_train_domain_svds.png",
        ),
        CodeSpec(
            filename="models/train_domain_svds.py",
            source=ROOT / "models" / "train_domain_svds.py",
            segments=[
                SegmentSpec("Domain config", ["mal_user_"], 8, 16),
                SegmentSpec("Domain ratings SQL", ["du.username LIKE"], 8, 12),
            ],
            highlight=["mal_user_", "ml25m_user_", "ANIME", "MOVIE", "du.username LIKE", "dt.title_type"],
            caption="Train riêng anime và movie để tránh trộn hai user-space rời rạc.",
            output="code_slide04_domain_query.png",
        ),
        CodeSpec(
            filename="models/content_engine.py",
            source=ROOT / "models" / "content_engine.py",
            segments=[
                SegmentSpec("Sentinel + genres text", ["FALLBACK_TEXT"], 4, 24),
                SegmentSpec("Build content_text", ["content_text"], 10, 8),
            ],
            highlight=["FALLBACK_TEXT", "Not available due to source API error", "content_text", "primary_title", "genres_text", "synopsis"],
            caption="Xây dựng content_text từ tên, thể loại và mô tả; loại metadata lỗi API.",
            output="code_slide05_content_text.png",
        ),
        CodeSpec(
            filename="models/content_engine.py",
            source=ROOT / "models" / "content_engine.py",
            segments=[
                SegmentSpec("TF-IDF vectorizer", ["TfidfVectorizer"], 4, 14),
                SegmentSpec("Cosine similarity", ["cosine_similarity"], 4, 12),
            ],
            highlight=["TfidfVectorizer", "stop_words", "ngram_range", "min_df", "max_features", "cosine_similarity", "argsort"],
            caption="TF-IDF vector hóa metadata, cosine similarity tìm top-N title tương tự.",
            output="code_slide05_tfidf_cosine.png",
        ),
        CodeSpec(
            filename="models/domain_router_recommender.py",
            source=ROOT / "models" / "domain_router_recommender.py",
            segments=[SegmentSpec("Hybrid score formula", ["score = alpha * svd_score"], 10, 12)],
            highlight=["use_svd", "svd_score", "content_score", "score = alpha", "fallback", "score_source"],
            caption="Hybrid scoring kết hợp SVD score và content score theo trọng số alpha.",
            output="code_slide06_hybrid_score.png",
        ),
        CodeSpec(
            filename="models/domain_router_recommender.py",
            source=ROOT / "models" / "domain_router_recommender.py",
            segments=[
                SegmentSpec("Title type routing", ["title_type_to_domain"], 1, 12),
                SegmentSpec("Username routing", ["username.startswith"], 4, 10),
            ],
            highlight=["mal_user_", "ml25m_user_", "ANIME", "MOVIE", "anime", "movie"],
            caption="Domain Router chọn đúng model theo user prefix hoặc title_type.",
            output="code_slide06_domain_router.png",
        ),
        CodeSpec(
            filename="api/main.py",
            source=ROOT / "api" / "main.py",
            segments=[
                SegmentSpec("Status endpoints", ["@app.get(\"/status"], 4, 28),
                SegmentSpec("Recommendation endpoints", ["@app.get(\"/recommend/user"], 4, 32),
                SegmentSpec("Metrics endpoint", ["@app.get(\"/metrics"], 3, 10),
            ],
            highlight=["@app.get", "@app.post", "/status", "/pipeline/status", "/search", "/recommend", "/metrics"],
            caption="FastAPI cung cấp endpoint cho 6 tab Streamlit.",
            output="code_slide07_api_endpoints.png",
        ),
        CodeSpec(
            filename="app/streamlit_app.py",
            source=ROOT / "app" / "streamlit_app.py",
            segments=[SegmentSpec("Streamlit tabs", ["st.tabs"], 5, 16)],
            highlight=["st.tabs", "Tổng quan", "Người dùng mới", "Gợi ý cá nhân", "Nội dung tương tự", "Tìm kiếm", "Đánh giá mô hình"],
            caption="Streamlit có 6 tab demo đúng theo luồng frontend.",
            output="code_slide07_streamlit_tabs.png",
        ),
    ]


def generate_diagrams() -> list[Path]:
    return [
        diagram_01(),
        diagram_02(),
        diagram_03(),
        diagram_04(),
        diagram_05(),
        diagram_06(),
        diagram_07(),
        diagram_08(),
        diagram_09(),
        diagram_10(),
    ]


def generate_code_images() -> tuple[list[Path], list[dict]]:
    outputs = []
    report = []
    for spec in code_specs():
        path, found = render_code_screenshot(spec)
        outputs.append(path)
        report.append(
            {
                "image": path,
                "source": spec.source.relative_to(ROOT),
                "segments": found,
                "caption": spec.caption,
            }
        )
    metric_path, metric_segments = render_metrics_source()
    outputs.append(metric_path)
    report.append(
        {
            "image": metric_path,
            "source": Path("models/evaluation_domain_router_results.json"),
            "segments": metric_segments,
            "caption": "Nguồn metric stable domain-router summary dùng cho slide kết quả.",
        }
    )
    return outputs, report


def write_report(diagrams: list[Path], code_images: list[Path], code_report: list[dict]) -> list[str]:
    needs = []
    lines = [
        "# Generated Phản Biện Assets",
        "",
        "Tất cả ảnh được tạo bằng script `scripts/generate_phanbien_images.py`.",
        "Script chỉ đọc source/artifact thật trong project; không tạo dashboard/pgAdmin giả.",
        "",
        "## Diagram / Infographic Images",
        "",
    ]
    for path in diagrams:
        lines.append(f"- `{path.relative_to(ROOT)}`")
    lines.extend(["", "## Code Screenshot Images", ""])
    for path in code_images:
        lines.append(f"- `{path.relative_to(ROOT)}`")
    lines.extend(["", "## Code Screenshot Source Audit", ""])
    for item in code_report:
        lines.append(f"### `{item['image'].relative_to(ROOT)}`")
        lines.append("")
        lines.append(f"- Source: `{item['source']}`")
        lines.append(f"- Caption: {item['caption']}")
        for seg in item["segments"]:
            status = seg["status"]
            if status != "OK":
                needs.append(f"{item['image'].name}: {seg['label']}")
            start = seg["start"] if seg["start"] is not None else "N/A"
            end = seg["end"] if seg["end"] is not None else "N/A"
            lines.append(
                f"- Segment: {seg['label']} | lines `{start}-{end}` | keywords `{', '.join(seg['keywords'])}` | {status}"
            )
        lines.append("")
    lines.extend(
        [
            "## Manual Screenshots Still Needed",
            "",
            "- Streamlit tab `Tổng quan` thật.",
            "- Streamlit tab `Người dùng mới` trước/sau khi rating thật.",
            "- Streamlit tab `Đánh giá mô hình` thật nếu cần đưa UI thật vào slide.",
            "- pgAdmin bảng `fact_ratings` thật.",
            "- pgAdmin Query Tool với demo `BEGIN -> INSERT -> ROLLBACK` thật.",
            "",
            "## Corrections Applied Before Generation",
            "",
            "- Không dùng text bị lỗi encoding trong attachment; script dùng tiếng Việt UTF-8 trực tiếp.",
            "- Không tạo pgAdmin hoặc Streamlit giả; các ảnh đó được liệt kê là cần chụp thủ công.",
            "- Metric slide 10 chỉ dùng stable domain-router summary từ `models/evaluation_domain_router_results.json`; không trộn NDCG@10/HitRate@10 từ experiment khác.",
            "- Các đoạn code không liền nhau được render thành nhiều panel đọc từ file thật.",
        ]
    )
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")
    return needs


def main() -> None:
    ensure_dirs()
    diagrams = generate_diagrams()
    code_images, code_report = generate_code_images()
    needs = write_report(diagrams, code_images, code_report)
    print(f"Diagram images created: {len(diagrams)}")
    print(f"Code screenshot images created: {len(code_images)}")
    print(f"Output directory: {OUT_DIR}")
    if needs:
        print("NEEDS_MANUAL_REVIEW:")
        for item in needs:
            print(f"- {item}")
    else:
        print("NEEDS_MANUAL_REVIEW: none")


if __name__ == "__main__":
    main()
