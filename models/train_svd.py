from __future__ import annotations

import argparse
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "models" / "svd_model.pkl"


def connect_db():
    load_dotenv(ROOT / ".env")
    db_url = os.getenv("POSTGRES_URL")
    if not db_url:
        raise SystemExit("[ERROR] POSTGRES_URL is not configured in .env")
    return create_engine(db_url, pool_pre_ping=True)


def load_ratings(limit: int | None = None) -> pd.DataFrame:
    engine = connect_db()
    sql = """
        SELECT user_id::text AS user_id,
               title_id::text AS title_id,
               rating_score::float AS rating
        FROM fact_ratings
        WHERE rating_score IS NOT NULL
        ORDER BY rating_id
    """
    params = {}
    if limit:
        sql += " LIMIT :limit"
        params["limit"] = limit

    with engine.connect() as conn:
        ratings = pd.read_sql_query(text(sql), conn, params=params)

    if ratings.empty:
        raise SystemExit("[ERROR] No rows found in fact_ratings")

    return ratings


def train_svd(args: argparse.Namespace) -> tuple[float, float]:
    try:
        from surprise import BaselineOnly, Dataset, Reader, SVD, accuracy, dump
        from surprise.model_selection import train_test_split
    except ImportError as exc:
        raise SystemExit(
            "[ERROR] scikit-surprise is not installed. "
            "Run: python -m pip install -r requirements.txt"
        ) from exc

    ratings = load_ratings(args.limit)
    print(f"Loaded {len(ratings):,} ratings")
    print(f"Unique users: {ratings['user_id'].nunique():,}")
    print(f"Unique titles: {ratings['title_id'].nunique():,}")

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
        verbose=True,
    )
    model.fit(trainset)

    predictions = model.test(testset)
    rmse = accuracy.rmse(predictions, verbose=True)
    mae = accuracy.mae(predictions, verbose=True)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    dump.dump(str(args.output), algo=model)
    print(f"Saved model to {args.output}")

    if rmse < args.target_rmse:
        print(f"PASS: RMSE {rmse:.4f} < target {args.target_rmse:.4f}")
    else:
        print(f"WARN: RMSE {rmse:.4f} >= target {args.target_rmse:.4f}")

    if args.compare_baseline:
        print("\nBaselineOnly comparison")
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
        baseline_rmse = accuracy.rmse(baseline_predictions, verbose=True)
        baseline_mae = accuracy.mae(baseline_predictions, verbose=True)
        delta = baseline_rmse - rmse
        print(
            f"SVD vs BaselineOnly RMSE delta: {delta:.4f} "
            f"({'SVD better' if delta > 0 else 'BaselineOnly better or tied'})"
        )
        print(f"BaselineOnly summary: RMSE={baseline_rmse:.4f}, MAE={baseline_mae:.4f}")

    return rmse, mae


def main() -> None:
    parser = argparse.ArgumentParser(description="Train SVD model on fact_ratings")
    parser.add_argument("--limit", type=int, default=None, help="Optional row limit for quick experiments")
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
    parser.add_argument("--target-rmse", type=float, default=1.0)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    train_svd(args)


if __name__ == "__main__":
    main()
