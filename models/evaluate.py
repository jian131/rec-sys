from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from content_engine import ContentEngine
from train_svd import load_ratings


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "models" / "evaluation_results.json"


def normalize_rating(score: float, minimum: float = 1.0, maximum: float = 10.0) -> float:
    value = (float(score) - minimum) / (maximum - minimum)
    return max(0.0, min(1.0, value))


@dataclass
class RankingStats:
    users: int = 0
    hits_at_5: int = 0
    hits_at_10: int = 0
    recommended_titles: set[int] = field(default_factory=set)

    def update(self, recommendations: list[int], relevant_titles: set[int]) -> None:
        self.users += 1
        self.hits_at_5 += len(set(recommendations[:5]) & relevant_titles)
        self.hits_at_10 += len(set(recommendations[:10]) & relevant_titles)
        self.recommended_titles.update(recommendations[:10])

    def as_metrics(self, catalog_size: int) -> dict:
        if self.users == 0:
            return {
                "precision_at_5": 0.0,
                "precision_at_10": 0.0,
                "coverage": 0.0,
                "evaluated_users": 0,
                "unique_recommended_titles": 0,
            }
        return {
            "precision_at_5": self.hits_at_5 / (self.users * 5),
            "precision_at_10": self.hits_at_10 / (self.users * 10),
            "coverage": len(self.recommended_titles) / catalog_size if catalog_size else 0.0,
            "evaluated_users": self.users,
            "unique_recommended_titles": len(self.recommended_titles),
        }


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_surprise_split(args: argparse.Namespace):
    try:
        from surprise import Dataset, Reader
        from surprise.model_selection import train_test_split
    except ImportError as exc:
        raise SystemExit(
            "[ERROR] scikit-surprise is not installed. Use the Python 3.12 environment."
        ) from exc

    ratings = load_ratings(args.limit)
    reader = Reader(rating_scale=(1, 10))
    dataset = Dataset.load_from_df(ratings[["user_id", "title_id", "rating"]], reader)
    trainset, testset = train_test_split(
        dataset,
        test_size=args.test_size,
        random_state=args.random_state,
    )
    return ratings, trainset, testset


def train_svd_model(trainset, args: argparse.Namespace):
    try:
        from surprise import SVD
    except ImportError as exc:
        raise SystemExit(
            "[ERROR] scikit-surprise is not installed. Use the Python 3.12 environment."
        ) from exc

    model = SVD(
        n_factors=args.n_factors,
        n_epochs=args.n_epochs,
        lr_all=args.lr_all,
        reg_all=args.reg_all,
        random_state=args.random_state,
        verbose=False,
    )
    model.fit(trainset)
    return model


def evaluate_svd(model, testset: list[tuple[str, str, float]]) -> tuple[float, float]:
    from surprise import accuracy

    predictions = model.test(testset)
    rmse = accuracy.rmse(predictions, verbose=False)
    mae = accuracy.mae(predictions, verbose=False)
    return float(rmse), float(mae)


def train_records_by_user(trainset) -> tuple[dict[int, list[tuple[int, float]]], dict[int, set[int]]]:
    ratings_by_user: dict[int, list[tuple[int, float]]] = defaultdict(list)
    seen_by_user: dict[int, set[int]] = defaultdict(set)
    for inner_uid, inner_iid, rating in trainset.all_ratings():
        user_id = int(trainset.to_raw_uid(inner_uid))
        title_id = int(trainset.to_raw_iid(inner_iid))
        rating_value = float(rating)
        ratings_by_user[user_id].append((title_id, rating_value))
        seen_by_user[user_id].add(title_id)

    for rows in ratings_by_user.values():
        rows.sort(key=lambda item: (-item[1], item[0]))
    return ratings_by_user, seen_by_user


def relevant_test_titles(
    testset: list[tuple[str, str, float]],
    content_title_ids: set[int],
    relevance_threshold: float,
) -> dict[int, set[int]]:
    relevant_by_user: dict[int, set[int]] = defaultdict(set)
    for raw_uid, raw_iid, rating in testset:
        title_id = int(raw_iid)
        if float(rating) >= relevance_threshold and title_id in content_title_ids:
            relevant_by_user[int(raw_uid)].add(title_id)
    return relevant_by_user


def title_rows_for_user_seeds(
    train_rows: list[tuple[int, float]],
    row_by_title_id: dict[int, int],
    max_seeds: int,
) -> list[int]:
    seed_rows: list[int] = []
    used_title_ids: set[int] = set()
    for title_id, _rating in train_rows:
        if title_id in used_title_ids or title_id not in row_by_title_id:
            continue
        seed_rows.append(row_by_title_id[title_id])
        used_title_ids.add(title_id)
        if len(seed_rows) >= max_seeds:
            break
    return seed_rows


def max_content_scores(content_engine: ContentEngine, seed_rows: list[int]) -> np.ndarray:
    similarities = content_engine.matrix[seed_rows] @ content_engine.matrix.T
    if len(seed_rows) == 1:
        return similarities.toarray().ravel()
    row_max = similarities.max(axis=0)
    return row_max.toarray().ravel() if hasattr(row_max, "toarray") else np.asarray(row_max).ravel()


def candidate_indices(
    scores: np.ndarray,
    title_ids: np.ndarray,
    seen_titles: set[int],
    candidate_pool: int,
) -> list[int]:
    if candidate_pool <= 0:
        return []

    candidate_count = min(len(scores), max(candidate_pool + len(seen_titles), candidate_pool))
    candidate_count = min(candidate_count, len(scores))
    if candidate_count == 0:
        return []

    top_indices = np.argpartition(-scores, candidate_count - 1)[:candidate_count]
    top_indices = top_indices[np.argsort(-scores[top_indices])]

    filtered: list[int] = []
    for idx in top_indices:
        if scores[idx] <= 0:
            break
        if int(title_ids[idx]) in seen_titles:
            continue
        filtered.append(int(idx))
        if len(filtered) >= candidate_pool:
            break
    return filtered


def normalized_svd_scores(model, user_id: int, candidate_title_ids: list[int]) -> np.ndarray:
    trainset = model.trainset
    try:
        inner_uid = trainset.to_inner_uid(str(user_id))
        user_bias = float(model.bu[inner_uid])
        user_factors = model.pu[inner_uid]
    except ValueError:
        user_bias = 0.0
        user_factors = None

    raw_scores: list[float] = []
    for title_id in candidate_title_ids:
        try:
            inner_iid = trainset.to_inner_iid(str(title_id))
            item_bias = float(model.bi[inner_iid])
            if user_factors is not None:
                factor_score = float(np.dot(user_factors, model.qi[inner_iid]))
            else:
                factor_score = 0.0
        except ValueError:
            item_bias = 0.0
            factor_score = 0.0
        estimate = float(trainset.global_mean + user_bias + item_bias + factor_score)
        estimate = max(1.0, min(10.0, estimate))
        raw_scores.append(normalize_rating(estimate))
    return np.asarray(raw_scores, dtype=float)


def evaluate_rankers(
    content_engine: ContentEngine,
    svd_model,
    train_by_user: dict[int, list[tuple[int, float]]],
    seen_by_user: dict[int, set[int]],
    relevant_by_user: dict[int, set[int]],
    args: argparse.Namespace,
) -> tuple[dict, dict[float, dict], dict]:
    title_ids = content_engine.titles["title_id"].astype(int).to_numpy()
    row_by_title_id = content_engine.row_by_title_id
    catalog_size = len(title_ids)

    content_stats = RankingStats()
    hybrid_stats = {alpha: RankingStats() for alpha in args.alphas}

    users = sorted(relevant_by_user)
    if args.max_users:
        rng = np.random.default_rng(args.random_state)
        sample_size = min(args.max_users, len(users))
        users = sorted(int(user) for user in rng.choice(users, size=sample_size, replace=False))

    skipped_no_train_seed = 0
    for position, user_id in enumerate(users, 1):
        train_rows = train_by_user.get(user_id, [])
        seed_rows = title_rows_for_user_seeds(train_rows, row_by_title_id, args.max_seeds)
        if not seed_rows:
            skipped_no_train_seed += 1
            continue

        scores = max_content_scores(content_engine, seed_rows)
        indices = candidate_indices(
            scores=scores,
            title_ids=title_ids,
            seen_titles=seen_by_user.get(user_id, set()),
            candidate_pool=args.candidate_pool,
        )
        if not indices:
            continue

        candidate_title_ids = [int(title_ids[idx]) for idx in indices]
        content_recommendations = candidate_title_ids[:10]
        relevant = relevant_by_user[user_id]
        content_stats.update(content_recommendations, relevant)

        candidate_content_scores = np.asarray([float(scores[idx]) for idx in indices], dtype=float)
        candidate_svd_scores = normalized_svd_scores(svd_model, user_id, candidate_title_ids)
        for alpha in args.alphas:
            hybrid_scores = alpha * candidate_svd_scores + (1 - alpha) * candidate_content_scores
            order = np.argsort(-hybrid_scores)[:10]
            hybrid_recommendations = [candidate_title_ids[int(idx)] for idx in order]
            hybrid_stats[alpha].update(hybrid_recommendations, relevant)

        if args.progress_every and position % args.progress_every == 0:
            print(f"Evaluated ranking users: {position:,}/{len(users):,}", flush=True)

    content_metrics = content_stats.as_metrics(catalog_size)
    hybrid_metrics = {alpha: stats.as_metrics(catalog_size) for alpha, stats in hybrid_stats.items()}
    metadata = {
        "eligible_relevance_users": len(relevant_by_user),
        "sampled_users": len(users),
        "skipped_no_train_seed": skipped_no_train_seed,
        "content_catalog_size": catalog_size,
        "candidate_pool": args.candidate_pool,
        "max_seeds": args.max_seeds,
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


def print_table(rows: list[dict]) -> None:
    print("| Phuong phap | RMSE | MAE | P@5 | P@10 | Coverage |")
    print("|---|---:|---:|---:|---:|---:|")
    for row in rows:
        print(
            "| {method} | {rmse} | {mae} | {p5} | {p10} | {coverage} |".format(
                method=row["method"],
                rmse="-" if row["rmse"] is None else f"{row['rmse']:.4f}",
                mae="-" if row["mae"] is None else f"{row['mae']:.4f}",
                p5="-" if row["precision_at_5"] is None else f"{row['precision_at_5']:.4f}",
                p10="-" if row["precision_at_10"] is None else f"{row['precision_at_10']:.4f}",
                coverage="-" if row["coverage"] is None else f"{row['coverage']:.2%}",
            )
        )


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Evaluate SVD, content, and hybrid recommenders")
    parser.add_argument("--limit", type=int, default=None, help="Optional ratings limit for quick experiments")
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
    parser.add_argument("--max-users", type=int, default=None, help="Optional sampled user cap for quick experiments")
    parser.add_argument("--progress-every", type=int, default=1000)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    print("Loading ratings and creating shared 80/20 split...", flush=True)
    ratings, trainset, testset = build_surprise_split(args)
    print(
        f"Ratings={len(ratings):,}, train={trainset.n_ratings:,}, test={len(testset):,}, "
        f"rating_scale=(1, 10)",
        flush=True,
    )

    print("Training SVD for evaluation split...", flush=True)
    svd_model = train_svd_model(trainset, args)
    svd_rmse, svd_mae = evaluate_svd(svd_model, testset)
    print(f"SVD Only: RMSE={svd_rmse:.4f}, MAE={svd_mae:.4f}", flush=True)

    print("Building content matrix...", flush=True)
    content_engine = ContentEngine.build()
    content_title_ids = {int(title_id) for title_id in content_engine.titles["title_id"]}
    train_by_user, seen_by_user = train_records_by_user(trainset)
    relevant_by_user = relevant_test_titles(
        testset=testset,
        content_title_ids=content_title_ids,
        relevance_threshold=args.relevance_threshold,
    )

    print(
        f"Evaluating content and hybrid rankers on {len(relevant_by_user):,} users "
        f"with relevant test titles (rating >= {args.relevance_threshold:g})...",
        flush=True,
    )
    content_metrics, hybrid_metrics, ranking_meta = evaluate_rankers(
        content_engine=content_engine,
        svd_model=svd_model,
        train_by_user=train_by_user,
        seen_by_user=seen_by_user,
        relevant_by_user=relevant_by_user,
        args=args,
    )

    rows = [
        method_row("SVD Only", svd_rmse, svd_mae, None, None, None),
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

    hybrid_rows = [row for row in rows if row["method"].startswith("Hybrid")]
    best_hybrid = max(
        hybrid_rows,
        key=lambda row: (
            row["precision_at_10"] or 0.0,
            row["precision_at_5"] or 0.0,
            row["coverage"] or 0.0,
        ),
    )

    print_table(rows)
    print(
        f"Best hybrid alpha by P@10: {best_hybrid['alpha']:g} "
        f"(P@10={best_hybrid['precision_at_10']:.4f})",
        flush=True,
    )

    output = {
        "generated_at": utc_now(),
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
        "data": {
            "ratings": int(len(ratings)),
            "users": int(ratings["user_id"].nunique()),
            "rated_titles": int(ratings["title_id"].nunique()),
            "train_ratings": int(trainset.n_ratings),
            "test_ratings": int(len(testset)),
            **ranking_meta,
        },
        "methods": rows,
        "best_hybrid_alpha": best_hybrid["alpha"],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved evaluation results to {args.output}", flush=True)


if __name__ == "__main__":
    main()
