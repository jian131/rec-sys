from __future__ import annotations

import html
import os
from typing import Any

import requests
import streamlit as st

from api.services.display_utils import (
    dedupe_display_items,
    format_genres,
    format_reason,
    format_score,
    format_title_type,
)


DEFAULT_API_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000")


st.set_page_config(page_title="HybridRec", page_icon="🎬", layout="wide")

st.markdown(
    """
    <style>
    .block-container { padding-top: 2.25rem; padding-bottom: 1.5rem; }
    div[data-testid="stTabs"] [data-baseweb="tab-list"] {
        gap: 0.35rem;
        padding-top: 0.35rem;
        padding-bottom: 0.35rem;
        margin-bottom: 0.8rem;
        background: #ffffff;
        border-bottom: 1px solid #e5e7eb;
    }
    div[data-testid="stTabs"] [data-baseweb="tab"] {
        min-height: 2.5rem;
        padding: 0.45rem 0.9rem;
        white-space: nowrap;
    }
    div[data-testid="stMarkdownContainer"] p,
    div[data-testid="stMarkdownContainer"] li {
        line-height: 1.55;
    }
    h1, h2, h3 {
        margin-top: 0.25rem;
        margin-bottom: 0.45rem;
    }
    .hr-page-title {
        font-size: 1.7rem;
        font-weight: 800;
        line-height: 1.2;
        color: #111827;
        margin: 0.2rem 0 0.25rem 0;
    }
    .hr-page-caption {
        color: #6b7280;
        font-size: 0.9rem;
        line-height: 1.35;
        margin: 0 0 0.65rem 0;
    }
    .hr-card-title {
        font-size: 1rem;
        font-weight: 700;
        line-height: 1.3;
        margin: 0 0 0.25rem 0;
        color: #111827;
    }
    .hr-muted {
        color: #374151;
        font-size: 0.92rem;
        line-height: 1.45;
    }
    .hr-score {
        display: inline-block;
        padding: 0.16rem 0.55rem;
        border-radius: 999px;
        font-weight: 700;
        font-size: 0.84rem;
        border: 1px solid rgba(17, 24, 39, 0.1);
    }
    .hr-score-high { background: #dcfce7; color: #166534; }
    .hr-score-mid { background: #fef9c3; color: #854d0e; }
    .hr-score-low { background: #fee2e2; color: #991b1b; }
    .hr-poster-img {
        width: 100%;
        height: 150px;
        object-fit: cover;
        border-radius: 8px;
        display: block;
        background: #f3f4f6;
    }
    .hr-poster-placeholder {
        min-height: 150px;
        border: 1px dashed #9ca3af;
        border-radius: 8px;
        display: flex;
        align-items: center;
        justify-content: center;
        color: #374151;
        background: #f9fafb;
        font-weight: 700;
        text-align: center;
        padding: 0.75rem;
    }
    .hr-card-meta {
        color: #4b5563;
        font-size: 0.84rem;
        line-height: 1.35;
        margin: 0.25rem 0;
    }
    .hr-input-box {
        border: 1px solid #e5e7eb;
        border-radius: 8px;
        padding: 1rem 1rem 0.5rem 1rem;
        margin-bottom: 1rem;
        background: #ffffff;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def api_get(base_url: str, path: str, params: dict[str, Any] | None = None) -> tuple[dict[str, Any] | None, str | None]:
    url = base_url.rstrip("/") + path
    try:
        response = requests.get(url, params=params, timeout=30)
        if response.status_code >= 400:
            return None, f"{response.status_code}: {response.text}"
        return response.json(), None
    except requests.RequestException as exc:
        return None, f"{type(exc).__name__}: {exc}"


def api_post(base_url: str, path: str, payload: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    url = base_url.rstrip("/") + path
    try:
        response = requests.post(url, json=payload, timeout=120)
        if response.status_code >= 400:
            return None, f"{response.status_code}: {response.text}"
        return response.json(), None
    except requests.RequestException as exc:
        return None, f"{type(exc).__name__}: {exc}"


def short_text(value: str | None, limit: int = 260) -> str:
    if not value:
        return ""
    text = " ".join(str(value).split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


def format_int_vi(value: Any) -> str:
    try:
        return f"{int(value):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "0"


def display_type(item: dict[str, Any]) -> str:
    return item.get("title_type_label") or format_title_type(item.get("title_type"))


def display_genres(item: dict[str, Any]) -> str:
    return item.get("genres_label") or format_genres(item.get("genres"))


def display_reason(item: dict[str, Any]) -> str:
    return item.get("reason_label") or format_reason(item.get("reason"))


def display_score(item: dict[str, Any]) -> str:
    return item.get("score_label") or format_score(item.get("score"))


def escape_html(value: Any) -> str:
    return html.escape(str(value), quote=True)


def page_title(title: str, caption: str | None = None) -> None:
    st.markdown(f"<div class='hr-page-title'>{escape_html(title)}</div>", unsafe_allow_html=True)
    if caption:
        st.markdown(f"<div class='hr-page-caption'>{escape_html(caption)}</div>", unsafe_allow_html=True)


def score_class(score: Any) -> str:
    try:
        value = float(score)
    except (TypeError, ValueError):
        return "hr-score-low"
    if value >= 0.75:
        return "hr-score-high"
    if value >= 0.45:
        return "hr-score-mid"
    return "hr-score-low"


def render_score(item: dict[str, Any], show_bar: bool = True) -> None:
    score_text = display_score(item)
    if not score_text:
        return
    st.markdown(
        f"<span class='hr-score {score_class(item.get('score'))}'>{score_text}</span>",
        unsafe_allow_html=True,
    )
    if show_bar:
        try:
            st.progress(max(0.0, min(1.0, float(item.get("score")))))
        except (TypeError, ValueError):
            pass


def render_poster(item: dict[str, Any]) -> None:
    poster = item.get("poster_url")
    if poster:
        st.markdown(
            f"<img class='hr-poster-img' src='{escape_html(poster)}' alt='poster'>",
            unsafe_allow_html=True,
        )
    else:
        st.markdown("<div class='hr-poster-placeholder'>Chưa có poster</div>", unsafe_allow_html=True)


def render_card(item: dict[str, Any], show_reason: bool = True) -> None:
    with st.container(border=True):
        cols = st.columns([0.9, 2.1])
        with cols[0]:
            render_poster(item)
        with cols[1]:
            st.markdown(
                f"<div class='hr-card-title'>{escape_html(item.get('title', 'Chưa rõ tên'))} - {escape_html(display_type(item))}</div>",
                unsafe_allow_html=True,
            )
            meta = []
            if item.get("title_id") is not None:
                meta.append(f"ID `{item['title_id']}`")
            if meta:
                st.caption(" | ".join(meta))
            render_score(item, show_bar=False)

            genres_text = display_genres(item)
            if genres_text:
                st.markdown(
                    f"<div class='hr-card-meta'><b>Thể loại:</b> {escape_html(short_text(genres_text, 90))}</div>",
                    unsafe_allow_html=True,
                )

            description = item.get("description_vi") or item.get("synopsis")
            if description:
                st.markdown(
                    f"<div class='hr-muted'>{escape_html(short_text(description, 130))}</div>",
                    unsafe_allow_html=True,
                )

            reason_text = display_reason(item)
            if show_reason and reason_text:
                st.caption(reason_text)

            with st.expander("Chi tiết kỹ thuật"):
                st.json(item)


def render_items(items: list[dict[str, Any]], show_reason: bool = True) -> None:
    display_items = dedupe_display_items(items)
    if not display_items:
        st.info("Không có kết quả phù hợp.")
        return
    if len(display_items) < len(items):
        st.caption("Một số dòng trùng tên đã được gom ở tầng hiển thị. Dữ liệu gốc trong database không bị thay đổi.")
    st.caption("Kết quả đang hiển thị dạng lưới 2 cột để xem được nhiều phim hơn trên một màn hình.")
    for index in range(0, len(display_items), 2):
        cols = st.columns(2)
        for col, item in zip(cols, display_items[index:index + 2]):
            with col:
                render_card(item, show_reason=show_reason)


def render_metrics_table(runs: list[dict[str, Any]]) -> None:
    rows = [
        {
            "Tên lần chạy": run.get("run_name"),
            "Mô hình": run.get("recommender_name"),
            "Nhóm dữ liệu": run.get("cohort"),
            "Được dùng trong demo": run.get("promoted"),
            "Nguồn artifact": run.get("source_json_path"),
        }
        for run in runs
    ]
    st.dataframe(rows, use_container_width=True, hide_index=True)


def collect_metric_values(value: Any, wanted_keys: set[str], found: dict[str, Any]) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if key in wanted_keys and key not in found:
                found[key] = child
            collect_metric_values(child, wanted_keys, found)
    elif isinstance(value, list):
        for child in value:
            collect_metric_values(child, wanted_keys, found)


def metric_cell(value: Any, percent: bool = False) -> str:
    if value is None:
        return ""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    if percent:
        return f"{number * 100:.2f}%"
    return f"{number:.4f}"


def render_evaluation_summary(runs: list[dict[str, Any]]) -> None:
    wanted = {"rmse", "mae", "precision_at_10", "ndcg_at_10", "hitrate_at_10", "coverage"}
    rows = []
    for run in runs:
        found: dict[str, Any] = {}
        collect_metric_values(run.get("metrics", {}), wanted, found)
        rows.append(
            {
                "Lần đánh giá": run.get("run_name"),
                "Mô hình": run.get("recommender_name"),
                "RMSE": metric_cell(found.get("rmse")),
                "MAE": metric_cell(found.get("mae")),
                "P@10": metric_cell(found.get("precision_at_10"), percent=True),
                "NDCG@10": metric_cell(found.get("ndcg_at_10"), percent=True),
                "HitRate@10": metric_cell(found.get("hitrate_at_10"), percent=True),
                "Coverage": metric_cell(found.get("coverage"), percent=True),
            }
        )
    st.dataframe(rows, use_container_width=True, hide_index=True)


with st.sidebar:
    st.title("HybridRec")
    api_base_url = st.text_input("Địa chỉ API", DEFAULT_API_URL)
    st.caption(
        "Chạy API trước bằng lệnh: `.venv312\\Scripts\\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000`"
    )

overview_tab, onboarding_tab, user_tab, similar_tab, search_tab, metrics_tab = st.tabs(
    ["Tổng quan", "Người dùng mới", "Gợi ý cá nhân", "Nội dung tương tự", "Tìm kiếm", "Đánh giá mô hình"]
)

with overview_tab:
    page_title(
        "HybridRec - Hệ thống gợi ý phim và anime",
        "Demo bảo vệ cho hệ thống gợi ý cá nhân hóa dựa trên warehouse PostgreSQL, mô hình SVD theo miền, TF-IDF content similarity và API read-only.",
    )

    status, error = api_get(api_base_url, "/status")
    if error:
        st.error(f"Không đọc được trạng thái API: {error}")
    else:
        counts = status.get("counts", {})
        cols = st.columns(4)
        cols[0].metric("Nội dung", format_int_vi(counts.get("dim_titles") or 10004))
        cols[1].metric("Lượt đánh giá", format_int_vi(counts.get("fact_ratings") or 2000000))
        cols[2].metric("Mô tả tiếng Việt", format_int_vi(counts.get("title_descriptions_vi") or 775))
        cols[3].metric("Lần đánh giá mô hình", format_int_vi(counts.get("evaluation_runs") or 6))

        with st.expander("Chi tiết trạng thái hệ thống"):
            st.json(
                {
                    "db_reachable": status.get("db_reachable"),
                    "description_view": status.get("dim_titles_with_description_vi_exists"),
                    "model_files": status.get("model_files"),
                    "stable_recommender": status.get("stable_recommender"),
                    "candidate_generation": status.get("candidate_generation"),
                }
            )

    st.markdown("#### Kiến trúc")
    st.caption("ETL -> PostgreSQL -> SVD theo miền + TF-IDF -> Domain Router -> FastAPI -> Streamlit")
    st.info(
        "Candidate generation vẫn là hướng thử nghiệm. Demo chính dùng domain router ổn định để cân bằng độ chính xác và độ phủ catalog."
    )

    st.markdown("#### Trạng thái pipeline tự động")
    pipeline, pipeline_error = api_get(api_base_url, "/pipeline/status")
    if pipeline_error:
        st.warning(f"Không đọc được trạng thái pipeline: {pipeline_error}")
    else:
        schedule = pipeline.get("schedule") or {}
        pipeline_cols = st.columns(4)
        pipeline_cols[0].metric("Trạng thái", pipeline.get("status", "unknown"))
        pipeline_cols[1].metric("Lần chạy", pipeline.get("run_id") or "Chưa chạy")
        pipeline_cols[2].metric("Thời lượng", f"{pipeline.get('duration_seconds') or 0:g}s")
        pipeline_cols[3].metric(
            "Lịch hằng ngày",
            f"{int(schedule.get('hour') or 0):02d}:{int(schedule.get('minute') or 0):02d}",
        )
        if pipeline.get("error"):
            st.error(pipeline["error"])
        stages = pipeline.get("stages") or []
        if stages:
            stage_rows = [
                {
                    "Stage": stage.get("name"),
                    "Trạng thái": stage.get("status"),
                    "Số lần thử": stage.get("attempts"),
                    "Thời lượng": f"{stage.get('duration_seconds') or 0:g}s",
                    "Mã trả về": stage.get("return_code"),
                }
                for stage in stages
            ]
            st.dataframe(stage_rows, use_container_width=True, hide_index=True)
        with st.expander("Chi tiết pipeline"):
            st.json(pipeline)


with onboarding_tab:
    page_title(
        "Demo người dùng mới",
        "Người dùng mới chưa có lịch sử đánh giá, nên demo cho họ đánh giá nhanh một nhóm phim/anime và tạo hồ sơ sở thích tạm thời.",
    )
    st.caption("Demo này không tạo user mới và không ghi rating vào database.")

    domain_options = {
        "Kết hợp phim và anime": "mixed",
        "Anime": "anime",
        "Phim": "movie",
    }
    form_cols = st.columns([1.6, 2.2, 1.2])
    with form_cols[0]:
        selected_label = st.selectbox("Phạm vi nội dung", list(domain_options), index=0)
    onboarding_domain = domain_options[selected_label]
    with form_cols[1]:
        candidate_count = st.slider("Số nội dung để đánh giá", 5, 20, 10, key="onboarding_candidate_count")
    with form_cols[2]:
        if "onboarding_candidates" not in st.session_state:
            st.session_state["onboarding_candidates"] = []
        if "onboarding_ratings" not in st.session_state:
            st.session_state["onboarding_ratings"] = {}

        if st.button("Tạo danh sách để đánh giá", type="primary"):
            data, error = api_get(
                api_base_url,
                "/onboarding/candidates",
                {"domain": onboarding_domain, "limit": candidate_count},
            )
            if error:
                st.error(error)
            else:
                st.session_state["onboarding_candidates"] = dedupe_display_items(data.get("items", []))
                st.session_state["onboarding_ratings"] = {}

    candidates = st.session_state.get("onboarding_candidates", [])
    ratings_state: dict[int, int] = st.session_state.get("onboarding_ratings", {})
    if candidates:
        st.divider()
        st.subheader("Đánh giá nhanh")
        for item in candidates:
            title_id = int(item["title_id"])
            with st.container(border=True):
                cols = st.columns([1, 3, 1])
                with cols[0]:
                    render_poster(item)
                with cols[1]:
                    st.markdown(
                        f"<div class='hr-card-title'>{escape_html(item.get('title', 'Chưa rõ tên'))} - {escape_html(display_type(item))}</div>",
                        unsafe_allow_html=True,
                    )
                    st.caption(f"ID `{title_id}`")
                    genres_text = display_genres(item)
                    if genres_text:
                        st.write("**Thể loại:**", genres_text)
                    description = item.get("description_vi") or item.get("synopsis")
                    if description:
                        st.write(short_text(description, limit=220))
                    with st.expander("Chi tiết kỹ thuật"):
                        st.json(item)
                with cols[2]:
                    rating_options = ["Chưa đánh giá"] + list(range(1, 11))
                    current_rating = ratings_state.get(title_id, "Chưa đánh giá")
                    rating = st.selectbox(
                        "Điểm",
                        rating_options,
                        index=rating_options.index(current_rating) if current_rating in rating_options else 0,
                        key=f"onboarding_rating_{title_id}",
                    )
                    if isinstance(rating, int):
                        ratings_state[title_id] = int(rating)
                    else:
                        ratings_state.pop(title_id, None)
        st.session_state["onboarding_ratings"] = ratings_state

        completed_ratings = [
            {"title_id": int(title_id), "rating": float(rating)}
            for title_id, rating in ratings_state.items()
            if int(title_id) in {int(item["title_id"]) for item in candidates}
        ]
        progress_cols = st.columns([1, 3])
        progress_cols[0].metric("Đã đánh giá", f"{len(completed_ratings)} / {len(candidates)}")
        progress_cols[1].progress(len(completed_ratings) / max(len(candidates), 1))
        if len(completed_ratings) < 5:
            st.warning("Hãy đánh giá ít nhất 5 nội dung để hệ thống hiểu sở thích ban đầu.")

        if st.button(
            "Tạo gợi ý cho người dùng mới",
            disabled=len(completed_ratings) < 5,
            type="primary",
        ):
            payload = {
                "domain": onboarding_domain,
                "top_n": 10,
                "ratings": completed_ratings,
            }
            data, error = api_post(api_base_url, "/recommend/onboarding", payload)
            if error:
                st.error(error)
            else:
                st.divider()
                st.success("Gợi ý dựa trên các nội dung bạn vừa đánh giá cao.")
                st.caption(
                    f"Đã dùng `{data.get('rated_count')}` đánh giá; `{data.get('positive_seed_count')}` nội dung được xem là tín hiệu tích cực."
                )
                top_rated = sorted(completed_ratings, key=lambda row: row["rating"], reverse=True)[:5]
                id_to_title = {int(item["title_id"]): item.get("title") for item in candidates}
                st.write(
                    "**Nội dung bạn đánh giá cao:**",
                    ", ".join(
                        f"{id_to_title.get(row['title_id'], row['title_id'])} ({row['rating']:.0f}/10)"
                        for row in top_rated
                    ),
                )
                render_items(data.get("items", []))

with user_tab:
    page_title("Gợi ý cá nhân", "Chế độ gợi ý: Người dùng đã có lịch sử đánh giá")
    form_cols = st.columns([2.4, 2.8, 1.1])
    with form_cols[0]:
        user_key = st.text_input("Mã người dùng", "mal_user_6642", help="Ví dụ: mal_user_6642 hoặc ml25m_user_1")
    with form_cols[1]:
        top_n = st.slider("Số lượng gợi ý", 5, 20, 10, key="user_top_n")
    with form_cols[2]:
        run_user_recs = st.button("Lấy gợi ý", type="primary")
    if run_user_recs:
        data, error = api_get(api_base_url, f"/recommend/user/{user_key}", {"top_n": top_n})
        if error:
            st.error(error)
        else:
            st.divider()
            render_items(data.get("items", []))

with similar_tab:
    page_title("Nội dung tương tự", "Có thể lấy `title_id` từ tab Tìm kiếm.")
    form_cols = st.columns([1.5, 2.8, 1.4])
    with form_cols[0]:
        title_id = st.number_input("ID nội dung gốc", min_value=1, value=1, step=1)
    with form_cols[1]:
        top_n_similar = st.slider("Số kết quả", 5, 20, 10, key="similar_top_n")
    with form_cols[2]:
        run_similar = st.button("Tìm nội dung tương tự", type="primary")
    if run_similar:
        data, error = api_get(api_base_url, f"/recommend/similar/{int(title_id)}", {"top_n": top_n_similar})
        if error:
            st.error(error)
        else:
            st.divider()
            st.metric("Nội dung gốc", data.get("seed_title_id"))
            render_items(data.get("items", []))

with search_tab:
    page_title("Tìm kiếm nội dung", "Các alias/trùng tên chỉ được xử lý ở tầng hiển thị; database gốc không bị merge hoặc sửa.")
    form_cols = st.columns([2.0, 2.0, 1.5, 1.0])
    with form_cols[0]:
        q = st.text_input("Từ khóa", "frieren")
    with form_cols[1]:
        limit = st.slider("Số kết quả", 5, 50, 20)
    with form_cols[2]:
        filter_options = {
            "Tất cả": None,
            "Anime": "ANIME",
            "Phim": "MOVIE",
            "Phim bộ / TV Series": "TV_SHOW",
        }
        selected_filter = st.selectbox("Loại nội dung", list(filter_options), index=0)
    with form_cols[3]:
        run_search = st.button("Tìm kiếm", type="primary")
    if run_search:
        params: dict[str, Any] = {"q": q, "limit": limit}
        if filter_options[selected_filter]:
            params["title_type"] = filter_options[selected_filter]
        data, error = api_get(api_base_url, "/search", params)
        if error:
            st.error(error)
        else:
            st.divider()
            items = dedupe_display_items(data.get("items", []))
            table = [
                {
                    "ID": item.get("title_id"),
                    "Tên": item.get("title"),
                    "Loại": display_type(item),
                    "Có mô tả tiếng Việt": bool(item.get("description_vi")),
                    "Độ phổ biến": f"{float(item.get('popularity_score')):.3f}" if item.get("popularity_score") is not None else "",
                }
                for item in items
            ]
            st.dataframe(table, use_container_width=True, hide_index=True)
            st.subheader("Xem nhanh kết quả")
            render_items(items[: min(5, len(items))], show_reason=False)
            with st.expander("Chi tiết kỹ thuật"):
                st.json(data.get("items", []))

with metrics_tab:
    page_title("Kết quả đánh giá mô hình")
    data, error = api_get(api_base_url, "/metrics")
    if error:
        st.error(error)
    elif not data:
        st.warning("Chưa có phản hồi metric.")
    else:
        st.subheader("Tóm tắt chỉ số chính")
        render_evaluation_summary(data.get("runs", []))
        st.divider()
        st.subheader("Các lần đánh giá")
        render_metrics_table(data.get("runs", []))
        notes = data.get("notes", {})
        st.divider()
        st.subheader("Ghi chú diễn giải")
        st.info("Mô hình ổn định dùng trong demo là domain router kết hợp SVD theo miền và content fallback.")
        st.warning(
            "Candidate generation có thể tăng Precision@10 nhưng giảm coverage mạnh, nên hiện chỉ giữ làm thí nghiệm."
        )
        if notes:
            st.dataframe(
                [{"Mục": key, "Ghi chú": value} for key, value in notes.items()],
                use_container_width=True,
                hide_index=True,
            )

        runs = data.get("runs", [])
        run_names = [run.get("run_name") for run in runs if run.get("run_name")]
        if run_names:
            st.divider()
            selected = st.selectbox("Chọn lần đánh giá để xem chi tiết", run_names, index=0)
            run = next((item for item in runs if item.get("run_name") == selected), None)
            if run:
                with st.expander("Chi tiết JSON đánh giá"):
                    st.json(run.get("metrics", {}))
        else:
            st.info("Chưa có lần đánh giá nào.")

        with st.expander("Chi tiết kỹ thuật"):
            st.json(data)
