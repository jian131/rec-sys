from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from content_engine import ContentEngine
from evaluate_cohorts import (
    RankingStats,
    masked_candidate_indices,
    max_content_scores,
    normalized_svd_scores,
    seed_rows_for_user,
    train_records_by_user_for_cohort,
)
from train_domain_svds import DOMAINS, load_domain_ratings


ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "models" / "model_weights"
ANIME_MODEL = MODEL_DIR / "svd_anime.pkl"
MOVIE_MODEL = MODEL_DIR / "svd_movie.pkl"
PREVIOUS_COHORT_RESULTS = ROOT / "models" / "evaluation_cohort_results.json"
DEFAULT_JSON_OUTPUT = ROOT / "models" / "evaluation_domain_router_results.json"
DEFAULT_REPORT_OUTPUT = ROOT / "reports" / "domain_router_evaluation_report.md"


@dataclass
class DomainEvalResult:
    key: str
    label: str
    model_path: str
    ratings: int
    users: int
    rated_titles: int
    train_ratings: int
    test_ratings: int
    test_users: int
    test_titles: int
    rmse: float
    mae: float
    squared_error_sum: float
    abs_error_sum: float
    content_stats: RankingStats
    hybrid_stats: dict[float, RankingStats]
    candidate_titles: int
    eligible_relevance_users: int
    sampled_users: int
    skipped_no_train_seed: int
    skipped_no_candidates: int
    methods: list[dict]
    best_hybrid: dict


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_svd(path: Path):
    try:
        from surprise import dump
    except ImportError as exc:
        raise SystemExit(
            "[ERROR] scikit-surprise is not installed. Use the Python 3.12 environment."
        ) from exc
    if not path.exists():
        raise SystemExit(f"[ERROR] Missing model artifact: {path}")
    _, model = dump.load(str(path))
    return model


def build_split(ratings, args: argparse.Namespace):
    try:
        from surprise import Dataset, Reader
        from surprise.model_selection import train_test_split
    except ImportError as exc:
        raise SystemExit(
            "[ERROR] scikit-surprise is not installed. Use the Python 3.12 environment."
        ) from exc
    reader = Reader(rating_scale=(1, 10))
    dataset = Dataset.load_from_df(ratings[["user_id", "title_id", "rating"]], reader)
    return train_test_split(dataset, test_size=args.test_size, random_state=args.random_state)


def prediction_metrics(model, testset: list[tuple[str, str, float]]) -> dict:
    squared = 0.0
    absolute = 0.0
    users: set[str] = set()
    titles: set[str] = set()
    for prediction in model.test(testset):
        error = float(prediction.est) - float(prediction.r_ui)
        squared += error * error
        absolute += abs(error)
        users.add(str(prediction.uid))
        titles.add(str(prediction.iid))
    count = len(testset)
    if count == 0:
        return {
            "rmse": 0.0,
            "mae": 0.0,
            "squared_error_sum": 0.0,
            "abs_error_sum": 0.0,
            "test_users": 0,
            "test_titles": 0,
        }
    return {
        "rmse": float(np.sqrt(squared / count)),
        "mae": float(absolute / count),
        "squared_error_sum": float(squared),
        "abs_error_sum": float(absolute),
        "test_users": int(len(users)),
        "test_titles": int(len(titles)),
    }


def relevant_titles(
    testset: list[tuple[str, str, float]],
    allowed_title_ids: set[int],
    threshold: float,
) -> dict[int, set[int]]:
    output: dict[int, set[int]] = {}
    for raw_uid, raw_iid, rating in testset:
        title_id = int(raw_iid)
        if title_id not in allowed_title_ids:
            continue
        if float(rating) < threshold:
            continue
        output.setdefault(int(raw_uid), set()).add(title_id)
    return output


def evaluate_rankers_with_stats(
    content_engine: ContentEngine,
    svd_model,
    train_by_user: dict[int, list[tuple[int, float]]],
    seen_by_user: dict[int, set[int]],
    relevant_by_user: dict[int, set[int]],
    allowed_title_ids: set[int],
    args: argparse.Namespace,
) -> tuple[RankingStats, dict[float, RankingStats], dict]:
    title_ids = content_engine.titles["title_id"].astype(int).to_numpy()
    row_by_title_id = content_engine.row_by_title_id
    allowed_mask = np.asarray([int(title_id) in allowed_title_ids for title_id in title_ids], dtype=bool)
    candidate_catalog_size = int(np.count_nonzero(allowed_mask))

    content_stats = RankingStats()
    hybrid_stats = {alpha: RankingStats() for alpha in args.alphas}
    users = sorted(relevant_by_user)
    if args.sample_users:
        rng = np.random.default_rng(args.random_state)
        sample_size = min(args.sample_users, len(users))
        users = sorted(int(user) for user in rng.choice(users, size=sample_size, replace=False))

    skipped_no_train_seed = 0
    skipped_no_candidates = 0
    for position, user_id in enumerate(users, 1):
        seed_rows = seed_rows_for_user(
            train_rows=train_by_user.get(user_id, []),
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

        content_scores = np.asarray([float(scores[idx]) for idx in indices], dtype=float)
        svd_scores = normalized_svd_scores(svd_model, user_id, candidate_title_ids)
        for alpha in args.alphas:
            hybrid_scores = alpha * svd_scores + (1 - alpha) * content_scores
            order = np.argsort(-hybrid_scores)[:10]
            recommendations = [candidate_title_ids[int(idx)] for idx in order]
            hybrid_stats[alpha].update(recommendations, relevant)

        if args.progress_every and position % args.progress_every == 0:
            print(f"  ranking users: {position:,}/{len(users):,}", flush=True)

    meta = {
        "eligible_relevance_users": int(len(relevant_by_user)),
        "sampled_users": int(len(users)),
        "skipped_no_train_seed": int(skipped_no_train_seed),
        "skipped_no_candidates": int(skipped_no_candidates),
        "candidate_titles": int(candidate_catalog_size),
    }
    return content_stats, hybrid_stats, meta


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


def best_hybrid_from_rows(rows: list[dict]) -> dict:
    hybrid_rows = [row for row in rows if row["method"].startswith("Hybrid")]
    return max(
        hybrid_rows,
        key=lambda row: (
            row.get("precision_at_10") or 0.0,
            row.get("precision_at_5") or 0.0,
            row.get("coverage") or 0.0,
        ),
    )


def rows_from_stats(
    rmse: float,
    mae: float,
    content_stats: RankingStats,
    hybrid_stats: dict[float, RankingStats],
    catalog_size: int,
    test_ratings: int,
    test_users: int,
    test_titles: int,
    alphas: list[float],
) -> tuple[list[dict], dict]:
    content_metrics = content_stats.as_metrics(catalog_size)
    rows = [
        method_row(
            "SVD Only",
            rmse,
            mae,
            None,
            None,
            None,
            test_ratings=test_ratings,
            test_users=test_users,
            test_titles=test_titles,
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
    for alpha in alphas:
        metrics = hybrid_stats[alpha].as_metrics(catalog_size)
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
    best = best_hybrid_from_rows(rows)
    return rows, {
        "alpha": best["alpha"],
        "precision_at_10": best["precision_at_10"],
        "precision_at_5": best["precision_at_5"],
        "coverage": best["coverage"],
        "evaluated_users": best.get("evaluated_users"),
    }


def evaluate_domain(
    domain_key: str,
    model_path: Path,
    content_engine: ContentEngine,
    content_title_types: dict[int, str],
    args: argparse.Namespace,
) -> DomainEvalResult:
    domain = DOMAINS[domain_key]
    print(f"Evaluating {domain.label}", flush=True)
    ratings = load_domain_ratings(domain, sample_size=None, random_state=args.random_state)
    if args.sample_ratings and args.sample_ratings < len(ratings):
        ratings = (
            ratings.sample(n=args.sample_ratings, random_state=args.random_state)
            .sort_index()
            .reset_index(drop=True)
        )
    trainset, testset = build_split(ratings, args)
    model = load_svd(model_path)
    pred = prediction_metrics(model, testset)

    allowed_title_ids = {
        int(title_id)
        for title_id, title_type in content_title_types.items()
        if title_type == domain.title_type
    }
    rel = relevant_titles(testset, allowed_title_ids, args.relevance_threshold)
    print(
        f"  ratings={len(ratings):,}, test={len(testset):,}, "
        f"relevant_users={len(rel):,}, candidates={len(allowed_title_ids):,}",
        flush=True,
    )

    train_by_user, seen_by_user = train_records_by_user_for_cohort(model.trainset)
    content_stats, hybrid_stats, rank_meta = evaluate_rankers_with_stats(
        content_engine=content_engine,
        svd_model=model,
        train_by_user=train_by_user,
        seen_by_user=seen_by_user,
        relevant_by_user=rel,
        allowed_title_ids=allowed_title_ids,
        args=args,
    )
    rows, best = rows_from_stats(
        rmse=pred["rmse"],
        mae=pred["mae"],
        content_stats=content_stats,
        hybrid_stats=hybrid_stats,
        catalog_size=rank_meta["candidate_titles"],
        test_ratings=len(testset),
        test_users=pred["test_users"],
        test_titles=pred["test_titles"],
        alphas=args.alphas,
    )

    return DomainEvalResult(
        key=domain_key,
        label=domain.label,
        model_path=str(model_path),
        ratings=int(len(ratings)),
        users=int(ratings["user_id"].nunique()),
        rated_titles=int(ratings["title_id"].nunique()),
        train_ratings=int(trainset.n_ratings),
        test_ratings=int(len(testset)),
        test_users=int(pred["test_users"]),
        test_titles=int(pred["test_titles"]),
        rmse=pred["rmse"],
        mae=pred["mae"],
        squared_error_sum=pred["squared_error_sum"],
        abs_error_sum=pred["abs_error_sum"],
        content_stats=content_stats,
        hybrid_stats=hybrid_stats,
        candidate_titles=rank_meta["candidate_titles"],
        eligible_relevance_users=rank_meta["eligible_relevance_users"],
        sampled_users=rank_meta["sampled_users"],
        skipped_no_train_seed=rank_meta["skipped_no_train_seed"],
        skipped_no_candidates=rank_meta["skipped_no_candidates"],
        methods=rows,
        best_hybrid=best,
    )


def aggregate_stats(stats: list[RankingStats]) -> RankingStats:
    merged = RankingStats()
    for item in stats:
        merged.users += item.users
        merged.hits_at_5 += item.hits_at_5
        merged.hits_at_10 += item.hits_at_10
        merged.recommended_titles.update(item.recommended_titles)
    return merged


def build_global_router_result(
    anime: DomainEvalResult,
    movie: DomainEvalResult,
    all_content_catalog_size: int,
    alphas: list[float],
) -> dict:
    test_ratings = anime.test_ratings + movie.test_ratings
    squared = anime.squared_error_sum + movie.squared_error_sum
    absolute = anime.abs_error_sum + movie.abs_error_sum
    rmse = float(np.sqrt(squared / test_ratings))
    mae = float(absolute / test_ratings)
    content_stats = aggregate_stats([anime.content_stats, movie.content_stats])
    hybrid_stats = {
        alpha: aggregate_stats([anime.hybrid_stats[alpha], movie.hybrid_stats[alpha]])
        for alpha in alphas
    }
    rows, best = rows_from_stats(
        rmse=rmse,
        mae=mae,
        content_stats=content_stats,
        hybrid_stats=hybrid_stats,
        catalog_size=all_content_catalog_size,
        test_ratings=test_ratings,
        test_users=anime.test_users + movie.test_users,
        test_titles=anime.test_titles + movie.test_titles,
        alphas=alphas,
    )
    return {
        "key": "global_router",
        "label": "Global / Domain Router",
        "description": "Anime users use anime SVD; movie users use movie SVD; no forced cross-domain SVD.",
        "data": {
            "ratings": anime.ratings + movie.ratings,
            "users": anime.users + movie.users,
            "rated_titles": anime.rated_titles + movie.rated_titles,
            "train_ratings": anime.train_ratings + movie.train_ratings,
            "test_ratings": test_ratings,
            "test_users": anime.test_users + movie.test_users,
            "test_titles": anime.test_titles + movie.test_titles,
        },
        "ranking": {
            "eligible_relevance_users": anime.eligible_relevance_users + movie.eligible_relevance_users,
            "sampled_users": anime.sampled_users + movie.sampled_users,
            "skipped_no_train_seed": anime.skipped_no_train_seed + movie.skipped_no_train_seed,
            "skipped_no_candidates": anime.skipped_no_candidates + movie.skipped_no_candidates,
            "candidate_titles": all_content_catalog_size,
            "candidate_pool": None,
        },
        "methods": rows,
        "best_hybrid": best,
    }


def domain_result_to_json(result: DomainEvalResult) -> dict:
    return {
        "key": result.key,
        "label": result.label,
        "model_path": result.model_path,
        "data": {
            "ratings": result.ratings,
            "users": result.users,
            "rated_titles": result.rated_titles,
            "train_ratings": result.train_ratings,
            "test_ratings": result.test_ratings,
            "test_users": result.test_users,
            "test_titles": result.test_titles,
        },
        "ranking": {
            "eligible_relevance_users": result.eligible_relevance_users,
            "sampled_users": result.sampled_users,
            "skipped_no_train_seed": result.skipped_no_train_seed,
            "skipped_no_candidates": result.skipped_no_candidates,
            "candidate_titles": result.candidate_titles,
        },
        "methods": result.methods,
        "best_hybrid": result.best_hybrid,
    }


def load_previous_results() -> dict:
    if not PREVIOUS_COHORT_RESULTS.exists():
        return {}
    return json.loads(PREVIOUS_COHORT_RESULTS.read_text(encoding="utf-8"))


def previous_summary(previous: dict) -> dict[str, dict]:
    out = {}
    for cohort in previous.get("cohorts", []):
        key = cohort.get("key")
        svd = next((row for row in cohort.get("methods", []) if row.get("method") == "SVD Only"), {})
        best = cohort.get("best_hybrid", {})
        out[key] = {
            "label": cohort.get("label"),
            "rmse": svd.get("rmse"),
            "mae": svd.get("mae"),
            "precision_at_10": best.get("precision_at_10"),
            "coverage": best.get("coverage"),
        }
    return out


def new_summary(cohorts: list[dict]) -> dict[str, dict]:
    mapping = {"anime": "mal_anime", "movie": "ml25m_movie", "global_router": "global_mixed"}
    out = {}
    for cohort in cohorts:
        previous_key = mapping[cohort["key"]]
        svd = next((row for row in cohort.get("methods", []) if row.get("method") == "SVD Only"), {})
        best = cohort.get("best_hybrid", {})
        out[previous_key] = {
            "label": cohort.get("label"),
            "rmse": svd.get("rmse"),
            "mae": svd.get("mae"),
            "precision_at_10": best.get("precision_at_10"),
            "coverage": best.get("coverage"),
        }
    return out


def metric_delta(new_value, old_value):
    if new_value is None or old_value is None:
        return None
    return float(new_value) - float(old_value)


def format_metric(value, digits: int = 4, percent: bool = False) -> str:
    if value is None:
        return "-"
    if percent:
        return f"{float(value):.2%}"
    return f"{float(value):.{digits}f}"


def markdown_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def write_report(output: dict, report_path: Path) -> None:
    previous = previous_summary(output.get("previous_cohort_results", {}))
    current = new_summary(output["cohorts"])
    labels = {
        "mal_anime": "MAL / Anime",
        "ml25m_movie": "ML-25M / Movie",
        "global_mixed": "Global mixed/router",
    }

    previous_rows = []
    current_rows = []
    delta_rows = []
    data_rows = []
    for key in ["mal_anime", "ml25m_movie", "global_mixed"]:
        old = previous.get(key, {})
        new = current.get(key, {})
        previous_rows.append(
            [
                labels[key],
                format_metric(old.get("rmse")),
                format_metric(old.get("mae")),
                format_metric(old.get("precision_at_10")),
                format_metric(old.get("coverage"), percent=True),
            ]
        )
        current_rows.append(
            [
                labels[key],
                format_metric(new.get("rmse")),
                format_metric(new.get("mae")),
                format_metric(new.get("precision_at_10")),
                format_metric(new.get("coverage"), percent=True),
            ]
        )
        delta_rows.append(
            [
                labels[key],
                format_metric(metric_delta(new.get("rmse"), old.get("rmse"))),
                format_metric(metric_delta(new.get("mae"), old.get("mae"))),
                format_metric(metric_delta(new.get("precision_at_10"), old.get("precision_at_10"))),
                format_metric(metric_delta(new.get("coverage"), old.get("coverage")), percent=True),
            ]
        )

    for cohort in output["cohorts"]:
        data = cohort["data"]
        ranking = cohort["ranking"]
        best = cohort["best_hybrid"]
        data_rows.append(
            [
                cohort["label"],
                f"{data['ratings']:,}",
                f"{data['users']:,}",
                f"{data['rated_titles']:,}",
                f"{data['test_ratings']:,}",
                f"{ranking['candidate_titles']:,}",
                f"{best.get('evaluated_users', 0):,}",
            ]
        )

    detailed_rows = []
    for cohort in output["cohorts"]:
        for row in cohort["methods"]:
            detailed_rows.append(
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

    lines = [
        "# Domain Router Evaluation Report - HybridRec",
        "",
        f"Ngay kiem tra: {output['generated_at']}",
        "",
        "## 1. Muc tieu",
        "",
        "Danh gia kien truc domain-specific sau ML-25M: anime SVD cho MAL/anime, movie SVD cho ML-25M/movie, va global/router khong ep SVD cross-domain.",
        "",
        "## 2. Baseline previous cohort results",
        "",
        markdown_table(
            ["Cohort", "RMSE", "MAE", "Best Hybrid P@10", "Coverage"],
            previous_rows,
        ),
        "",
        "## 3. New domain-router results",
        "",
        markdown_table(
            ["Cohort", "RMSE", "MAE", "Best Hybrid P@10", "Coverage"],
            current_rows,
        ),
        "",
        "## 4. Domain-router data summary",
        "",
        markdown_table(
            ["Cohort", "Ratings", "Users", "Rated titles", "Test ratings", "Candidate titles", "Users evaluated"],
            data_rows,
        ),
        "",
        "## 5. Delta vs previous",
        "",
        "Delta = domain-router minus previous global-SVD cohort. RMSE/MAE thap hon la tot; P@10/Coverage cao hon la tot.",
        "",
        markdown_table(
            ["Cohort", "Delta RMSE", "Delta MAE", "Delta P@10", "Delta Coverage"],
            delta_rows,
        ),
        "",
        "## 6. Full method table",
        "",
        markdown_table(
            ["Cohort", "Method", "RMSE", "MAE", "P@5", "P@10", "Coverage"],
            detailed_rows,
        ),
        "",
        "## 7. Interpretation",
        "",
        "- Domain-specific SVD tranh viec mot model global phai fit hai user-space tach roi.",
        "- Anime domain gan nhu giu on dinh vi du lieu MAL da sach va tuong doi nhat quan.",
        "- Movie domain co the chi cai thien nhe hoac van yeu vi subset ML-25M bi cap 1,000 ratings/movie, candidate generation dua tren TF-IDF metadata, va rating distribution MovieLens khac MAL.",
        "- Global/router nen duoc doc la tong hop hai domain rieng, khong phai mot SVD co kha nang hoc cau noi anime/movie.",
        "- Content/hybrid router la cau noi cho cold-start/cross-domain, nhung chua tao duoc collaborative signal cross-domain that su.",
        "",
        "## 8. Files",
        "",
        "- JSON: `models/evaluation_domain_router_results.json`",
        "- Report: `reports/domain_router_evaluation_report.md`",
        "- Models: `models/model_weights/svd_anime.pkl`, `models/model_weights/svd_movie.pkl`",
    ]
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def print_table(output: dict) -> None:
    print("| Cohort | Method | RMSE | MAE | P@5 | P@10 | Coverage |", flush=True)
    print("|---|---|---:|---:|---:|---:|---:|", flush=True)
    for cohort in output["cohorts"]:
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

    parser = argparse.ArgumentParser(description="Evaluate domain-specific router models")
    parser.add_argument("--progress-every", type=int, default=1000)
    parser.add_argument("--sample-users", type=int, default=None, help="Optional sampled ranking users per domain")
    parser.add_argument("--sample-ratings", type=int, default=None, help="Optional sampled ratings per domain")
    parser.add_argument("--alphas", type=float, nargs="+", default=[0.3, 0.5, 0.6, 0.7])
    parser.add_argument("--test-size", type=float, default=0.2)
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument("--relevance-threshold", type=float, default=8.0)
    parser.add_argument("--candidate-pool", type=int, default=500)
    parser.add_argument("--max-seeds", type=int, default=3)
    parser.add_argument("--output-json", type=Path, default=DEFAULT_JSON_OUTPUT)
    parser.add_argument("--output-report", type=Path, default=DEFAULT_REPORT_OUTPUT)
    args = parser.parse_args()

    print("Building shared content matrix...", flush=True)
    content_engine = ContentEngine.build()
    content_title_types = {
        int(row.title_id): str(row.title_type)
        for row in content_engine.titles[["title_id", "title_type"]].itertuples(index=False)
    }

    anime = evaluate_domain("anime", ANIME_MODEL, content_engine, content_title_types, args)
    movie = evaluate_domain("movie", MOVIE_MODEL, content_engine, content_title_types, args)
    global_router = build_global_router_result(
        anime=anime,
        movie=movie,
        all_content_catalog_size=len(content_title_types),
        alphas=args.alphas,
    )

    cohorts = [
        domain_result_to_json(anime),
        domain_result_to_json(movie),
        global_router,
    ]
    output = {
        "generated_at": utc_now(),
        "mode": "read_only_domain_router_evaluation_no_db_writes",
        "config": {
            "test_size": args.test_size,
            "random_state": args.random_state,
            "rating_scale": [1, 10],
            "relevance_threshold": args.relevance_threshold,
            "candidate_pool": args.candidate_pool,
            "max_seeds": args.max_seeds,
            "alphas": args.alphas,
            "sample_users": args.sample_users,
            "sample_ratings": args.sample_ratings,
            "model_paths": {
                "anime": str(ANIME_MODEL),
                "movie": str(MOVIE_MODEL),
            },
        },
        "previous_cohort_results": load_previous_results(),
        "cohorts": cohorts,
        "interpretation": {
            "architecture": "Separate SVD models per domain plus content fallback for cross-domain/cold-start.",
            "global_metric_note": "Global/router aggregates anime and movie domain results without forcing cross-domain SVD.",
        },
    }

    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    write_report(output, args.output_report)
    print_table(output)
    print(f"Saved JSON to {args.output_json}", flush=True)
    print(f"Saved report to {args.output_report}", flush=True)


if __name__ == "__main__":
    main()
