from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

from content_engine import ContentEngine
from evaluate import RankingStats, max_content_scores, normalized_svd_scores


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_JSON_OUTPUT = ROOT / "models" / "evaluation_cohort_results.json"
DEFAULT_REPORT_OUTPUT = ROOT / "reports" / "cohort_evaluation_report.md"
PREVIOUS_GLOBAL_OUTPUT = ROOT / "models" / "evaluation_results.json"
ML25M_INTEGRATION_REPORT = ROOT / "reports" / "ml25m_existing_movies_integration_report.md"


@dataclass(frozen=True)
class Cohort:
    key: str
    label: str
    user_prefix: str | None
    title_type: str | None
    description: str


COHORTS = [
    Cohort(
        key="mal_anime",
        label="MAL / Anime",
        user_prefix="mal_user_",
        title_type="ANIME",
        description="Users mal_user_% and titles ANIME",
    ),
    Cohort(
        key="ml25m_movie",
        label="ML-25M / Movie",
        user_prefix="ml25m_user_",
        title_type="MOVIE",
        description="Users ml25m_user_% and titles MOVIE",
    ),
    Cohort(
        key="global_mixed",
        label="Global mixed",
        user_prefix=None,
        title_type=None,
        description="All users and all rated titles",
    ),
]


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect_db():
    load_dotenv(ROOT / ".env")
    db_url = os.getenv("POSTGRES_URL")
    if not db_url:
        raise SystemExit("[ERROR] POSTGRES_URL is not configured in .env")
    return create_engine(db_url, pool_pre_ping=True)


def load_ratings_with_metadata(limit: int | None = None) -> pd.DataFrame:
    sql = """
        SELECT fr.user_id::text AS user_id,
               fr.title_id::text AS title_id,
               fr.rating_score::float AS rating,
               du.username,
               dt.title_type
        FROM fact_ratings fr
        JOIN dim_users du ON du.user_id = fr.user_id
        JOIN dim_titles dt ON dt.title_id = fr.title_id
        WHERE fr.rating_score IS NOT NULL
        ORDER BY fr.rating_id
    """
    params = {}
    if limit:
        sql += " LIMIT :limit"
        params["limit"] = int(limit)

    engine = connect_db()
    with engine.connect() as conn:
        ratings = pd.read_sql_query(text(sql), conn, params=params)

    if ratings.empty:
        raise SystemExit("[ERROR] No ratings found")

    ratings["username"] = ratings["username"].fillna("")
    ratings["title_type"] = ratings["title_type"].fillna("")
    return ratings


def train_svd_model(ratings: pd.DataFrame, args: argparse.Namespace):
    try:
        from surprise import Dataset, Reader, SVD
        from surprise.model_selection import train_test_split
    except ImportError as exc:
        raise SystemExit(
            "[ERROR] scikit-surprise is not installed. Use the Python 3.12 environment."
        ) from exc

    reader = Reader(rating_scale=(1, 10))
    dataset = Dataset.load_from_df(ratings[["user_id", "title_id", "rating"]], reader)
    trainset, testset = train_test_split(
        dataset,
        test_size=args.test_size,
        random_state=args.random_state,
    )
    model = SVD(
        n_factors=args.n_factors,
        n_epochs=args.n_epochs,
        lr_all=args.lr_all,
        reg_all=args.reg_all,
        random_state=args.random_state,
        verbose=False,
    )
    model.fit(trainset)
    return model, trainset, testset


def build_metadata_maps(ratings: pd.DataFrame) -> tuple[dict[str, str], dict[str, str]]:
    users = ratings.drop_duplicates("user_id").set_index("user_id")["username"].to_dict()
    titles = ratings.drop_duplicates("title_id").set_index("title_id")["title_type"].to_dict()
    return {str(k): str(v) for k, v in users.items()}, {str(k): str(v) for k, v in titles.items()}


def row_belongs_to_cohort(
    raw_uid: str,
    raw_iid: str,
    cohort: Cohort,
    username_by_user_id: dict[str, str],
    title_type_by_title_id: dict[str, str],
) -> bool:
    username = username_by_user_id.get(str(raw_uid), "")
    title_type = title_type_by_title_id.get(str(raw_iid), "")
    if cohort.user_prefix and not username.startswith(cohort.user_prefix):
        return False
    if cohort.title_type and title_type != cohort.title_type:
        return False
    return True


def dataframe_mask_for_cohort(ratings: pd.DataFrame, cohort: Cohort) -> pd.Series:
    mask = pd.Series(True, index=ratings.index)
    if cohort.user_prefix:
        mask &= ratings["username"].str.startswith(cohort.user_prefix)
    if cohort.title_type:
        mask &= ratings["title_type"].eq(cohort.title_type)
    return mask


def rmse_mae_for_cohort(
    predictions,
    cohort: Cohort,
    username_by_user_id: dict[str, str],
    title_type_by_title_id: dict[str, str],
) -> dict:
    errors: list[float] = []
    users: set[str] = set()
    titles: set[str] = set()
    for prediction in predictions:
        if not row_belongs_to_cohort(
            prediction.uid,
            prediction.iid,
            cohort,
            username_by_user_id,
            title_type_by_title_id,
        ):
            continue
        error = float(prediction.est) - float(prediction.r_ui)
        errors.append(error)
        users.add(str(prediction.uid))
        titles.add(str(prediction.iid))

    if not errors:
        return {
            "rmse": None,
            "mae": None,
            "test_ratings": 0,
            "test_users": 0,
            "test_titles": 0,
        }

    arr = np.asarray(errors, dtype=float)
    return {
        "rmse": float(np.sqrt(np.mean(np.square(arr)))),
        "mae": float(np.mean(np.abs(arr))),
        "test_ratings": int(len(errors)),
        "test_users": int(len(users)),
        "test_titles": int(len(titles)),
    }


def train_records_by_user_for_cohort(trainset) -> tuple[dict[int, list[tuple[int, float]]], dict[int, set[int]]]:
    ratings_by_user: dict[int, list[tuple[int, float]]] = {}
    seen_by_user: dict[int, set[int]] = {}
    for inner_uid, inner_iid, rating in trainset.all_ratings():
        user_id = int(trainset.to_raw_uid(inner_uid))
        title_id = int(trainset.to_raw_iid(inner_iid))
        ratings_by_user.setdefault(user_id, []).append((title_id, float(rating)))
        seen_by_user.setdefault(user_id, set()).add(title_id)

    for rows in ratings_by_user.values():
        rows.sort(key=lambda item: (-item[1], item[0]))
    return ratings_by_user, seen_by_user


def relevant_titles_for_cohort(
    testset: list[tuple[str, str, float]],
    cohort: Cohort,
    username_by_user_id: dict[str, str],
    title_type_by_title_id: dict[str, str],
    allowed_title_ids: set[int],
    relevance_threshold: float,
) -> dict[int, set[int]]:
    relevant_by_user: dict[int, set[int]] = {}
    for raw_uid, raw_iid, rating in testset:
        title_id = int(raw_iid)
        if title_id not in allowed_title_ids:
            continue
        if float(rating) < relevance_threshold:
            continue
        if not row_belongs_to_cohort(
            raw_uid,
            raw_iid,
            cohort,
            username_by_user_id,
            title_type_by_title_id,
        ):
            continue
        relevant_by_user.setdefault(int(raw_uid), set()).add(title_id)
    return relevant_by_user


def seed_rows_for_user(
    train_rows: list[tuple[int, float]],
    row_by_title_id: dict[int, int],
    allowed_title_ids: set[int],
    max_seeds: int,
) -> list[int]:
    seed_rows: list[int] = []
    used_title_ids: set[int] = set()
    for title_id, _rating in train_rows:
        if title_id in used_title_ids:
            continue
        if title_id not in allowed_title_ids:
            continue
        if title_id not in row_by_title_id:
            continue
        seed_rows.append(row_by_title_id[title_id])
        used_title_ids.add(title_id)
        if len(seed_rows) >= max_seeds:
            break
    return seed_rows


def masked_candidate_indices(
    scores: np.ndarray,
    allowed_mask: np.ndarray,
    seen_titles: set[int],
    row_by_title_id: dict[int, int],
    candidate_pool: int,
) -> list[int]:
    if candidate_pool <= 0:
        return []

    masked_scores = np.array(scores, copy=True)
    masked_scores[~allowed_mask] = -np.inf
    for title_id in seen_titles:
        row = row_by_title_id.get(int(title_id))
        if row is not None:
            masked_scores[row] = -np.inf

    positive_count = int(np.count_nonzero(masked_scores > 0))
    if positive_count == 0:
        return []

    candidate_count = min(candidate_pool, positive_count)
    top_indices = np.argpartition(-masked_scores, candidate_count - 1)[:candidate_count]
    top_indices = top_indices[np.argsort(-masked_scores[top_indices])]
    return [int(idx) for idx in top_indices if masked_scores[idx] > 0]


def evaluate_rankers_for_cohort(
    content_engine: ContentEngine,
    svd_model,
    train_by_user: dict[int, list[tuple[int, float]]],
    seen_by_user: dict[int, set[int]],
    relevant_by_user: dict[int, set[int]],
    allowed_title_ids: set[int],
    args: argparse.Namespace,
) -> tuple[dict, dict[float, dict], dict]:
    title_ids = content_engine.titles["title_id"].astype(int).to_numpy()
    row_by_title_id = content_engine.row_by_title_id
    allowed_mask = np.asarray([int(title_id) in allowed_title_ids for title_id in title_ids], dtype=bool)
    candidate_catalog_size = int(np.count_nonzero(allowed_mask))

    content_stats = RankingStats()
    hybrid_stats = {alpha: RankingStats() for alpha in args.alphas}

    users = sorted(relevant_by_user)
    if args.max_users:
        rng = np.random.default_rng(args.random_state)
        sample_size = min(args.max_users, len(users))
        users = sorted(int(user) for user in rng.choice(users, size=sample_size, replace=False))

    skipped_no_train_seed = 0
    skipped_no_candidates = 0
    for position, user_id in enumerate(users, 1):
        train_rows = train_by_user.get(user_id, [])
        seed_rows = seed_rows_for_user(
            train_rows=train_rows,
            row_by_title_id=row_by_title_id,
            allowed_title_ids=allowed_title_ids,
            max_seeds=args.max_seeds,
        )
        if not seed_rows:
            skipped_no_train_seed += 1
            continue

        scores = max_content_scores(content_engine, seed_rows)
        indices = masked_candidate_indices(
            scores=scores,
            allowed_mask=allowed_mask,
            seen_titles=seen_by_user.get(user_id, set()),
            row_by_title_id=row_by_title_id,
            candidate_pool=args.candidate_pool,
        )
        if not indices:
            skipped_no_candidates += 1
            continue

        candidate_title_ids = [int(title_ids[idx]) for idx in indices]
        relevant = relevant_by_user[user_id]
        content_stats.update(candidate_title_ids[:10], relevant)

        candidate_content_scores = np.asarray([float(scores[idx]) for idx in indices], dtype=float)
        candidate_svd_scores = normalized_svd_scores(svd_model, user_id, candidate_title_ids)
        for alpha in args.alphas:
            hybrid_scores = alpha * candidate_svd_scores + (1 - alpha) * candidate_content_scores
            order = np.argsort(-hybrid_scores)[:10]
            hybrid_recommendations = [candidate_title_ids[int(idx)] for idx in order]
            hybrid_stats[alpha].update(hybrid_recommendations, relevant)

        if args.progress_every and position % args.progress_every == 0:
            print(f"  ranking users: {position:,}/{len(users):,}", flush=True)

    content_metrics = content_stats.as_metrics(candidate_catalog_size)
    hybrid_metrics = {alpha: stats.as_metrics(candidate_catalog_size) for alpha, stats in hybrid_stats.items()}
    metadata = {
        "eligible_relevance_users": int(len(relevant_by_user)),
        "sampled_users": int(len(users)),
        "skipped_no_train_seed": int(skipped_no_train_seed),
        "skipped_no_candidates": int(skipped_no_candidates),
        "candidate_titles": int(candidate_catalog_size),
        "candidate_pool": int(args.candidate_pool),
        "max_seeds": int(args.max_seeds),
    }
    return content_metrics, hybrid_metrics, metadata


def method_row(method: str, rmse, mae, p5, p10, coverage, **extra) -> dict:
    return {
        "method": method,
        "rmse": rmse,
        "mae": mae,
        "precision_at_5": p5,
        "precision_at_10": p10,
        "coverage": coverage,
        **extra,
    }


def best_hybrid_alpha(rows: list[dict]) -> float | None:
    hybrid_rows = [row for row in rows if row["method"].startswith("Hybrid")]
    if not hybrid_rows:
        return None
    best = max(
        hybrid_rows,
        key=lambda row: (
            row.get("precision_at_10") or 0.0,
            row.get("precision_at_5") or 0.0,
            row.get("coverage") or 0.0,
        ),
    )
    return best.get("alpha")


def load_previous_global_summary() -> dict | None:
    if not PREVIOUS_GLOBAL_OUTPUT.exists():
        return None
    data = json.loads(PREVIOUS_GLOBAL_OUTPUT.read_text(encoding="utf-8"))
    methods = data.get("methods", [])
    svd = next((row for row in methods if row.get("method") == "SVD Only"), None)
    best_alpha = data.get("best_hybrid_alpha")
    best_row = next((row for row in methods if row.get("method") == f"Hybrid alpha={best_alpha}"), None)
    return {
        "source": str(PREVIOUS_GLOBAL_OUTPUT),
        "generated_at": data.get("generated_at"),
        "ratings": data.get("data", {}).get("ratings"),
        "test_ratings": data.get("data", {}).get("test_ratings"),
        "svd_rmse": None if not svd else svd.get("rmse"),
        "svd_mae": None if not svd else svd.get("mae"),
        "best_hybrid_alpha": best_alpha,
        "best_hybrid_precision_at_10": None if not best_row else best_row.get("precision_at_10"),
        "best_hybrid_coverage": None if not best_row else best_row.get("coverage"),
    }


def parse_percent(value: str) -> float | None:
    cleaned = value.strip().replace("`", "")
    if cleaned.endswith("%"):
        return float(cleaned[:-1]) / 100.0
    try:
        return float(cleaned)
    except ValueError:
        return None


def load_historical_milestones() -> list[dict]:
    if not ML25M_INTEGRATION_REPORT.exists():
        return []

    rows: list[dict] = []
    pattern = re.compile(r"^\|\s*(Before MovieLens|After MovieLens small|After ML-25M filtered)\s*\|")
    for line in ML25M_INTEGRATION_REPORT.read_text(encoding="utf-8").splitlines():
        if not pattern.match(line):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 7:
            continue
        rows.append(
            {
                "milestone": cells[0],
                "svd_rmse": parse_percent(cells[1]),
                "svd_mae": parse_percent(cells[2]),
                "baseline_rmse": parse_percent(cells[3]),
                "baseline_mae": parse_percent(cells[4]),
                "best_hybrid_precision_at_10": parse_percent(cells[5]),
                "best_hybrid_coverage": parse_percent(cells[6]),
            }
        )
    return rows


def format_metric(value, digits: int = 4, percent: bool = False) -> str:
    if value is None:
        return "-"
    if percent:
        return f"{float(value):.{2}%}"
    return f"{float(value):.{digits}f}"


def markdown_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(item) for item in row) + " |")
    return "\n".join(lines)


def write_markdown_report(results: dict, path: Path) -> None:
    cohort_rows = []
    metric_rows = []
    for cohort in results["cohorts"]:
        data = cohort["data"]
        ranking = cohort["ranking"]
        cohort_rows.append(
            [
                cohort["label"],
                f"{data['ratings']:,}",
                f"{data['users']:,}",
                f"{data['rated_titles']:,}",
                f"{data['test_ratings']:,}",
                f"{ranking['candidate_titles']:,}",
                f"{ranking['evaluated_users']:,}",
            ]
        )
        for row in cohort["methods"]:
            metric_rows.append(
                [
                    cohort["label"],
                    row["method"],
                    format_metric(row.get("rmse")),
                    format_metric(row.get("mae")),
                    format_metric(row.get("precision_at_5")),
                    format_metric(row.get("precision_at_10")),
                    format_metric(row.get("coverage"), percent=True),
                ]
            )

    previous = results.get("previous_global_evaluation")
    previous_lines = []
    if previous:
        previous_lines.append(
            markdown_table(
                ["Artifact", "Ratings", "Test ratings", "SVD RMSE", "SVD MAE", "Best alpha", "Best P@10", "Coverage"],
                [
                    [
                        "models/evaluation_results.json",
                        f"{previous.get('ratings'):,}" if previous.get("ratings") is not None else "-",
                        f"{previous.get('test_ratings'):,}" if previous.get("test_ratings") is not None else "-",
                        format_metric(previous.get("svd_rmse")),
                        format_metric(previous.get("svd_mae")),
                        str(previous.get("best_hybrid_alpha")),
                        format_metric(previous.get("best_hybrid_precision_at_10")),
                        format_metric(previous.get("best_hybrid_coverage"), percent=True),
                    ]
                ],
            )
        )
    else:
        previous_lines.append("Khong tim thay `models/evaluation_results.json`.")

    milestone_rows = []
    for row in results.get("historical_milestones", []):
        milestone_rows.append(
            [
                row["milestone"],
                format_metric(row.get("svd_rmse")),
                format_metric(row.get("svd_mae")),
                format_metric(row.get("best_hybrid_precision_at_10")),
                format_metric(row.get("best_hybrid_coverage"), percent=True),
            ]
        )

    global_best = next(item for item in results["cohorts"] if item["key"] == "global_mixed")["best_hybrid"]
    anime_best = next(item for item in results["cohorts"] if item["key"] == "mal_anime")["best_hybrid"]
    movie_best = next(item for item in results["cohorts"] if item["key"] == "ml25m_movie")["best_hybrid"]

    content = [
        "# Cohort Evaluation Report - HybridRec",
        "",
        f"Ngay kiem tra: {results['generated_at']}",
        "",
        "## 1. Muc tieu",
        "",
        "Danh gia rieng HybridRec sau khi tich hop ML-25M ma khong load them data, khong sua schema, khong ghi database. Cohort duoc chia theo user namespace va title type:",
        "",
        "- MAL / Anime: `mal_user_%` va `ANIME`.",
        "- ML-25M / Movie: `ml25m_user_%` va `MOVIE`.",
        "- Global mixed: toan bo ratings.",
        "",
        "## 2. Cau hinh danh gia",
        "",
        markdown_table(
            ["Tham so", "Gia tri"],
            [
                ["Split", f"{int((1 - results['config']['test_size']) * 100)}/{int(results['config']['test_size'] * 100)}"],
                ["Random state", str(results["config"]["random_state"])],
                ["Rating scale", "1-10"],
                ["Relevance threshold", str(results["config"]["relevance_threshold"])],
                ["Candidate pool", str(results["config"]["candidate_pool"])],
                ["Max seeds/user", str(results["config"]["max_seeds"])],
                ["Alphas", ", ".join(str(alpha) for alpha in results["config"]["alphas"])],
            ],
        ),
        "",
        "## 3. Cohort data summary",
        "",
        markdown_table(
            ["Cohort", "Ratings", "Users", "Rated titles", "Test ratings", "Candidate titles", "Ranking users evaluated"],
            cohort_rows,
        ),
        "",
        "## 4. Metrics",
        "",
        markdown_table(
            ["Cohort", "Method", "RMSE", "MAE", "P@5", "P@10", "Coverage"],
            metric_rows,
        ),
        "",
        "## 5. Best hybrid by cohort",
        "",
        markdown_table(
            ["Cohort", "Best alpha", "P@10", "Coverage"],
            [
                ["MAL / Anime", str(anime_best["alpha"]), format_metric(anime_best["precision_at_10"]), format_metric(anime_best["coverage"], percent=True)],
                ["ML-25M / Movie", str(movie_best["alpha"]), format_metric(movie_best["precision_at_10"]), format_metric(movie_best["coverage"], percent=True)],
                ["Global mixed", str(global_best["alpha"]), format_metric(global_best["precision_at_10"]), format_metric(global_best["coverage"], percent=True)],
            ],
        ),
        "",
        "## 6. Comparison with previous global evaluation artifact",
        "",
        "\n".join(previous_lines),
        "",
    ]

    if milestone_rows:
        content.extend(
            [
                "## 7. Historical milestone comparison",
                "",
                markdown_table(
                    ["Milestone", "SVD RMSE", "SVD MAE", "Best Hybrid P@10", "Best Hybrid Coverage"],
                    milestone_rows,
                ),
                "",
            ]
        )

    content.extend(
        [
            "## 8. Interpretation",
            "",
            "Global metric giam sau khi them ML-25M vi dataset hien tai gom hai cong dong user tach roi:",
            "",
            "- MAL users chi co interaction voi anime.",
            "- ML-25M users chi co interaction voi movie.",
            "- Hai nhom user khong overlap nen collaborative filtering khong hoc duoc cau noi hanh vi truc tiep giua anime va movie.",
            "- Rating distribution va catalog density cua MAL va MovieLens khac nhau, nen global RMSE/P@10 bi domain shift.",
            "",
            "Coverage tang vi ML-25M bo sung movie interaction that cho hang nghin movie da co metadata. Sau load, recommender co nhieu title movie co signal hon, nen so title duoc recommend it nhat mot lan tang. Noi cach khac: ML-25M cai thien do phu catalog, nhung global precision/RMSE chua tang vi bai toan da tro thanh multi-domain voi user spaces tach biet.",
            "",
            "Ket luan thuc te: cohort evaluation quan trong hon metric global don le. Can bao cao rieng anime, movie va combined de tranh ket luan sai ve tac dong cua ML-25M.",
            "",
            "## 9. Files",
            "",
            "- JSON: `models/evaluation_cohort_results.json`",
            "- Report: `reports/cohort_evaluation_report.md`",
        ]
    )

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(content) + "\n", encoding="utf-8")


def print_metric_table(results: dict) -> None:
    print("| Cohort | Method | RMSE | MAE | P@5 | P@10 | Coverage |", flush=True)
    print("|---|---|---:|---:|---:|---:|---:|", flush=True)
    for cohort in results["cohorts"]:
        for row in cohort["methods"]:
            print(
                "| {cohort} | {method} | {rmse} | {mae} | {p5} | {p10} | {coverage} |".format(
                    cohort=cohort["label"],
                    method=row["method"],
                    rmse=format_metric(row.get("rmse")),
                    mae=format_metric(row.get("mae")),
                    p5=format_metric(row.get("precision_at_5")),
                    p10=format_metric(row.get("precision_at_10")),
                    coverage=format_metric(row.get("coverage"), percent=True),
                ),
                flush=True,
            )


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Evaluate HybridRec by user/title cohorts")
    parser.add_argument("--limit", type=int, default=None, help="Optional ratings limit for smoke tests")
    parser.add_argument("--test-size", type=float, default=0.2)
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument("--n-factors", type=int, default=80)
    parser.add_argument("--n-epochs", type=int, default=80)
    parser.add_argument("--lr-all", type=float, default=0.004)
    parser.add_argument("--reg-all", type=float, default=0.10)
    parser.add_argument("--relevance-threshold", type=float, default=8.0)
    parser.add_argument("--candidate-pool", type=int, default=500)
    parser.add_argument("--max-seeds", type=int, default=3)
    parser.add_argument("--alphas", type=float, nargs="+", default=[0.3, 0.5, 0.6, 0.7])
    parser.add_argument("--max-users", type=int, default=None, help="Optional sampled ranking users per cohort")
    parser.add_argument("--progress-every", type=int, default=1000)
    parser.add_argument("--output", type=Path, default=DEFAULT_JSON_OUTPUT)
    parser.add_argument("--report-output", type=Path, default=DEFAULT_REPORT_OUTPUT)
    args = parser.parse_args()

    print("Loading ratings with user/title metadata...", flush=True)
    ratings = load_ratings_with_metadata(args.limit)
    username_by_user_id, title_type_by_title_id = build_metadata_maps(ratings)
    print(
        f"Loaded {len(ratings):,} ratings, {ratings['user_id'].nunique():,} users, "
        f"{ratings['title_id'].nunique():,} rated titles",
        flush=True,
    )

    print("Creating global 80/20 split and training SVD...", flush=True)
    svd_model, trainset, testset = train_svd_model(ratings, args)
    predictions = svd_model.test(testset)
    train_by_user, seen_by_user = train_records_by_user_for_cohort(trainset)
    print(f"Train ratings={trainset.n_ratings:,}, test ratings={len(testset):,}", flush=True)

    print("Building content matrix...", flush=True)
    content_engine = ContentEngine.build()
    content_title_types = {
        int(row.title_id): str(row.title_type)
        for row in content_engine.titles[["title_id", "title_type"]].itertuples(index=False)
    }
    all_content_title_ids = set(content_title_types)

    cohort_results = []
    for cohort in COHORTS:
        print(f"Evaluating cohort: {cohort.label}", flush=True)
        cohort_mask = dataframe_mask_for_cohort(ratings, cohort)
        cohort_df = ratings.loc[cohort_mask]
        allowed_title_ids = {
            title_id
            for title_id, title_type in content_title_types.items()
            if cohort.title_type is None or title_type == cohort.title_type
        }
        if cohort.key == "global_mixed":
            allowed_title_ids = set(all_content_title_ids)

        svd_metrics = rmse_mae_for_cohort(
            predictions=predictions,
            cohort=cohort,
            username_by_user_id=username_by_user_id,
            title_type_by_title_id=title_type_by_title_id,
        )
        relevant_by_user = relevant_titles_for_cohort(
            testset=testset,
            cohort=cohort,
            username_by_user_id=username_by_user_id,
            title_type_by_title_id=title_type_by_title_id,
            allowed_title_ids=allowed_title_ids,
            relevance_threshold=args.relevance_threshold,
        )
        print(
            f"  test_ratings={svd_metrics['test_ratings']:,}, "
            f"relevant_users={len(relevant_by_user):,}, candidate_titles={len(allowed_title_ids):,}",
            flush=True,
        )
        content_metrics, hybrid_metrics, ranking_meta = evaluate_rankers_for_cohort(
            content_engine=content_engine,
            svd_model=svd_model,
            train_by_user=train_by_user,
            seen_by_user=seen_by_user,
            relevant_by_user=relevant_by_user,
            allowed_title_ids=allowed_title_ids,
            args=args,
        )

        rows = [
            method_row(
                "SVD Only",
                svd_metrics["rmse"],
                svd_metrics["mae"],
                None,
                None,
                None,
                test_users=svd_metrics["test_users"],
                test_titles=svd_metrics["test_titles"],
                test_ratings=svd_metrics["test_ratings"],
            ),
            method_row(
                "Content-Based Only",
                None,
                None,
                content_metrics["precision_at_5"],
                content_metrics["precision_at_10"],
                content_metrics["coverage"],
                evaluated_users=content_metrics["evaluated_users"],
                unique_recommended_titles=content_metrics["unique_recommended_titles"],
            ),
        ]
        for alpha in args.alphas:
            metrics = hybrid_metrics[alpha]
            rows.append(
                method_row(
                    f"Hybrid alpha={alpha:g}",
                    None,
                    None,
                    metrics["precision_at_5"],
                    metrics["precision_at_10"],
                    metrics["coverage"],
                    alpha=alpha,
                    evaluated_users=metrics["evaluated_users"],
                    unique_recommended_titles=metrics["unique_recommended_titles"],
                )
            )

        best_alpha = best_hybrid_alpha(rows)
        best_row = next(row for row in rows if row.get("alpha") == best_alpha)
        ranking_meta["evaluated_users"] = int(best_row.get("evaluated_users", 0))

        cohort_results.append(
            {
                "key": cohort.key,
                "label": cohort.label,
                "description": cohort.description,
                "data": {
                    "ratings": int(len(cohort_df)),
                    "users": int(cohort_df["user_id"].nunique()),
                    "rated_titles": int(cohort_df["title_id"].nunique()),
                    "test_ratings": int(svd_metrics["test_ratings"]),
                    "test_users": int(svd_metrics["test_users"]),
                    "test_titles": int(svd_metrics["test_titles"]),
                    "train_ratings_total_split": int(trainset.n_ratings),
                },
                "ranking": ranking_meta,
                "methods": rows,
                "best_hybrid": {
                    "alpha": best_alpha,
                    "precision_at_10": best_row.get("precision_at_10"),
                    "precision_at_5": best_row.get("precision_at_5"),
                    "coverage": best_row.get("coverage"),
                    "evaluated_users": best_row.get("evaluated_users"),
                },
            }
        )

    output = {
        "generated_at": utc_now(),
        "mode": "read_only_db_cohort_evaluation_no_data_load_no_schema_change",
        "config": {
            "test_size": args.test_size,
            "random_state": args.random_state,
            "rating_scale": [1, 10],
            "relevance_threshold": args.relevance_threshold,
            "candidate_pool": args.candidate_pool,
            "max_seeds": args.max_seeds,
            "alphas": args.alphas,
            "max_users": args.max_users,
            "svd": {
                "n_factors": args.n_factors,
                "n_epochs": args.n_epochs,
                "lr_all": args.lr_all,
                "reg_all": args.reg_all,
            },
        },
        "overall_data": {
            "ratings": int(len(ratings)),
            "users": int(ratings["user_id"].nunique()),
            "rated_titles": int(ratings["title_id"].nunique()),
            "train_ratings": int(trainset.n_ratings),
            "test_ratings": int(len(testset)),
        },
        "previous_global_evaluation": load_previous_global_summary(),
        "historical_milestones": load_historical_milestones(),
        "cohorts": cohort_results,
        "interpretation": {
            "global_metric_drop_reason": (
                "MAL and ML-25M users are disjoint user spaces with different item domains, "
                "rating distributions, and catalog density. Global metrics mix both domains."
            ),
            "coverage_increase_reason": (
                "ML-25M adds real movie interactions for existing movie titles, increasing the "
                "number of catalog titles that can be recommended at least once."
            ),
            "recommended_next_step": "Report anime-only, movie-only, and combined metrics separately.",
        },
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    write_markdown_report(output, args.report_output)

    print_metric_table(output)
    print(f"Saved JSON to {args.output}", flush=True)
    print(f"Saved report to {args.report_output}", flush=True)


if __name__ == "__main__":
    main()
