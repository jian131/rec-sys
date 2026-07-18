from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_DIR = ROOT / "models" / "model_weights"


@dataclass(frozen=True)
class DomainConfig:
    key: str
    label: str
    user_prefix: str
    title_type: str
    output_name: str


DOMAINS = {
    "anime": DomainConfig(
        key="anime",
        label="Anime / MAL",
        user_prefix="mal_user_",
        title_type="ANIME",
        output_name="svd_anime.pkl",
    ),
    "movie": DomainConfig(
        key="movie",
        label="Movie / ML-25M",
        user_prefix="ml25m_user_",
        title_type="MOVIE",
        output_name="svd_movie.pkl",
    ),
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect_db():
    load_dotenv(ROOT / ".env")
    db_url = os.getenv("POSTGRES_URL")
    if not db_url:
        raise SystemExit("[ERROR] POSTGRES_URL is not configured in .env")
    return create_engine(db_url, pool_pre_ping=True)


def load_domain_ratings(domain: DomainConfig, sample_size: int | None, random_state: int) -> pd.DataFrame:
    sql = text(
        """
        SELECT fr.user_id::text AS user_id,
               fr.title_id::text AS title_id,
               fr.rating_score::float AS rating
        FROM fact_ratings fr
        JOIN dim_users du ON du.user_id = fr.user_id
        JOIN dim_titles dt ON dt.title_id = fr.title_id
        WHERE du.username LIKE :user_pattern
          AND dt.title_type = :title_type
          AND fr.rating_score IS NOT NULL
        ORDER BY fr.rating_id
        """
    )
    engine = connect_db()
    with engine.connect() as conn:
        ratings = pd.read_sql_query(
            sql,
            conn,
            params={
                "user_pattern": f"{domain.user_prefix}%",
                "title_type": domain.title_type,
            },
        )

    if ratings.empty:
        raise SystemExit(f"[ERROR] No ratings found for domain={domain.key}")

    if sample_size and sample_size < len(ratings):
        ratings = (
            ratings.sample(n=sample_size, random_state=random_state)
            .sort_index()
            .reset_index(drop=True)
        )
    return ratings


def train_one_domain(domain: DomainConfig, ratings: pd.DataFrame, args: argparse.Namespace) -> dict:
    try:
        from surprise import BaselineOnly, Dataset, Reader, SVD, accuracy, dump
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
    predictions = model.test(testset)
    rmse = float(accuracy.rmse(predictions, verbose=False))
    mae = float(accuracy.mae(predictions, verbose=False))

    model_path = args.output_dir / domain.output_name
    model_path.parent.mkdir(parents=True, exist_ok=True)
    dump.dump(str(model_path), algo=model)

    baseline_metrics = None
    if args.compare_baseline:
        baseline = BaselineOnly(
            bsl_options={
                "method": "als",
                "n_epochs": args.baseline_epochs,
                "reg_u": args.baseline_reg_u,
                "reg_i": args.baseline_reg_i,
            }
        )
        baseline.fit(trainset)
        baseline_predictions = baseline.test(testset)
        baseline_metrics = {
            "rmse": float(accuracy.rmse(baseline_predictions, verbose=False)),
            "mae": float(accuracy.mae(baseline_predictions, verbose=False)),
        }

    return {
        "domain": domain.key,
        "label": domain.label,
        "user_prefix": domain.user_prefix,
        "title_type": domain.title_type,
        "ratings_count": int(len(ratings)),
        "users_count": int(ratings["user_id"].nunique()),
        "titles_count": int(ratings["title_id"].nunique()),
        "train_ratings": int(trainset.n_ratings),
        "test_ratings": int(len(testset)),
        "rmse": rmse,
        "mae": mae,
        "baseline": baseline_metrics,
        "model_path": str(model_path),
    }


def save_metadata(results: dict[str, dict], args: argparse.Namespace) -> Path:
    output = {
        "generated_at": utc_now(),
        "train_script": "models/train_domain_svds.py",
        "mode": "read_only_db_domain_specific_svd_training",
        "random_state": args.random_state,
        "test_size": args.test_size,
        "rating_scale": [1, 10],
        "sample_size": args.sample_size,
        "hyperparameters": {
            "n_factors": args.n_factors,
            "n_epochs": args.n_epochs,
            "lr_all": args.lr_all,
            "reg_all": args.reg_all,
        },
        "domains": results,
    }
    metadata_path = args.output_dir / "svd_domain_metadata.json"
    metadata_path.parent.mkdir(parents=True, exist_ok=True)
    metadata_path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    return metadata_path


def selected_domains(value: str) -> list[DomainConfig]:
    if value == "all":
        return [DOMAINS["anime"], DOMAINS["movie"]]
    return [DOMAINS[value]]


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Train domain-specific SVD models")
    parser.add_argument("--domain", choices=["anime", "movie", "all"], default="all")
    parser.add_argument("--sample-size", type=int, default=None, help="Optional row sample per domain")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--test-size", type=float, default=0.2)
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument("--n-factors", type=int, default=80)
    parser.add_argument("--n-epochs", type=int, default=80)
    parser.add_argument("--lr-all", type=float, default=0.004)
    parser.add_argument("--reg-all", type=float, default=0.10)
    parser.add_argument("--compare-baseline", action="store_true")
    parser.add_argument("--baseline-epochs", type=int, default=20)
    parser.add_argument("--baseline-reg-u", type=float, default=15)
    parser.add_argument("--baseline-reg-i", type=float, default=10)
    args = parser.parse_args()

    args.output_dir = args.output_dir.resolve()
    results: dict[str, dict] = {}
    for domain in selected_domains(args.domain):
        print(f"\nTraining {domain.label} SVD", flush=True)
        ratings = load_domain_ratings(domain, args.sample_size, args.random_state)
        print(
            f"Loaded {len(ratings):,} ratings, "
            f"{ratings['user_id'].nunique():,} users, "
            f"{ratings['title_id'].nunique():,} titles",
            flush=True,
        )
        metrics = train_one_domain(domain, ratings, args)
        results[domain.key] = metrics
        print(
            f"{domain.label}: RMSE={metrics['rmse']:.4f}, MAE={metrics['mae']:.4f}",
            flush=True,
        )
        if metrics["baseline"]:
            print(
                f"BaselineOnly: RMSE={metrics['baseline']['rmse']:.4f}, "
                f"MAE={metrics['baseline']['mae']:.4f}",
                flush=True,
            )
        print(f"Saved model to {metrics['model_path']}", flush=True)

    metadata_path = save_metadata(results, args)
    print(f"\nSaved metadata to {metadata_path}", flush=True)


if __name__ == "__main__":
    main()
