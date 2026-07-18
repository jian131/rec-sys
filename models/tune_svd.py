from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from itertools import product
from pathlib import Path

from train_svd import load_ratings


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "models" / "svd_tuning_results.json"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_int_list(value: str) -> list[int]:
    return [int(item.strip()) for item in value.split(",") if item.strip()]


def parse_float_list(value: str) -> list[float]:
    return [float(item.strip()) for item in value.split(",") if item.strip()]


def write_results(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def build_split(args: argparse.Namespace):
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


def evaluate_algo(algo, trainset, testset) -> tuple[float, float, float]:
    from surprise import accuracy

    start = time.perf_counter()
    algo.fit(trainset)
    predictions = algo.test(testset)
    elapsed_seconds = time.perf_counter() - start
    rmse = accuracy.rmse(predictions, verbose=False)
    mae = accuracy.mae(predictions, verbose=False)
    return float(rmse), float(mae), float(elapsed_seconds)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Tune Surprise SVD on fact_ratings")
    parser.add_argument("--limit", type=int, default=None, help="Optional ratings limit for quick experiments")
    parser.add_argument("--test-size", type=float, default=0.2)
    parser.add_argument("--random-state", type=int, default=42)
    parser.add_argument("--n-factors", type=parse_int_list, default=parse_int_list("50,100,150"))
    parser.add_argument("--n-epochs", type=parse_int_list, default=parse_int_list("20,30"))
    parser.add_argument("--reg-all", type=parse_float_list, default=parse_float_list("0.02,0.05,0.1"))
    parser.add_argument("--lr-all", type=float, default=0.005)
    parser.add_argument("--target-rmse", type=float, default=1.0)
    parser.add_argument("--run-svdpp", action="store_true")
    parser.add_argument("--svdpp-n-factors", type=int, default=50)
    parser.add_argument("--svdpp-n-epochs", type=int, default=20)
    parser.add_argument("--svdpp-reg-all", type=float, default=None)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    try:
        from surprise import SVD, SVDpp
    except ImportError as exc:
        raise SystemExit(
            "[ERROR] scikit-surprise is not installed. Use the Python 3.12 environment."
        ) from exc

    ratings, trainset, testset = build_split(args)
    payload = {
        "generated_at": utc_now(),
        "config": {
            "rating_scale": [1, 10],
            "test_size": args.test_size,
            "random_state": args.random_state,
            "target_rmse": args.target_rmse,
            "lr_all": args.lr_all,
            "grid": {
                "n_factors": args.n_factors,
                "n_epochs": args.n_epochs,
                "reg_all": args.reg_all,
            },
        },
        "data": {
            "ratings": int(len(ratings)),
            "train_ratings": int(trainset.n_ratings),
            "test_ratings": int(len(testset)),
            "users": int(ratings["user_id"].nunique()),
            "rated_titles": int(ratings["title_id"].nunique()),
        },
        "svd_grid": [],
        "svdpp": None,
        "best": None,
        "target_met": False,
    }
    write_results(args.output, payload)

    combinations = list(product(args.n_factors, args.n_epochs, args.reg_all))
    print(f"Running SVD grid: {len(combinations)} configs on {len(ratings):,} ratings", flush=True)
    for index, (n_factors, n_epochs, reg_all) in enumerate(combinations, 1):
        print(
            f"[{index}/{len(combinations)}] SVD n_factors={n_factors}, "
            f"n_epochs={n_epochs}, lr_all={args.lr_all}, reg_all={reg_all}",
            flush=True,
        )
        algo = SVD(
            n_factors=n_factors,
            n_epochs=n_epochs,
            lr_all=args.lr_all,
            reg_all=reg_all,
            random_state=args.random_state,
            verbose=False,
        )
        rmse, mae, elapsed_seconds = evaluate_algo(algo, trainset, testset)
        result = {
            "algorithm": "SVD",
            "n_factors": n_factors,
            "n_epochs": n_epochs,
            "lr_all": args.lr_all,
            "reg_all": reg_all,
            "rmse": rmse,
            "mae": mae,
            "elapsed_seconds": elapsed_seconds,
        }
        payload["svd_grid"].append(result)
        best_grid = min(payload["svd_grid"], key=lambda row: row["rmse"])
        payload["best"] = best_grid
        payload["target_met"] = bool(best_grid["rmse"] < args.target_rmse)
        write_results(args.output, payload)
        print(f"    RMSE={rmse:.4f}, MAE={mae:.4f}, elapsed={elapsed_seconds:.1f}s", flush=True)

    best = payload["best"]
    print(
        f"Best SVD grid: RMSE={best['rmse']:.4f}, MAE={best['mae']:.4f}, "
        f"n_factors={best['n_factors']}, n_epochs={best['n_epochs']}, reg_all={best['reg_all']}",
        flush=True,
    )

    if args.run_svdpp and best["rmse"] >= args.target_rmse:
        svdpp_reg_all = args.svdpp_reg_all if args.svdpp_reg_all is not None else best["reg_all"]
        print(
            "Running SVDpp trial because SVD grid did not meet target: "
            f"n_factors={args.svdpp_n_factors}, n_epochs={args.svdpp_n_epochs}, "
            f"lr_all={args.lr_all}, reg_all={svdpp_reg_all}",
            flush=True,
        )
        algo = SVDpp(
            n_factors=args.svdpp_n_factors,
            n_epochs=args.svdpp_n_epochs,
            lr_all=args.lr_all,
            reg_all=svdpp_reg_all,
            random_state=args.random_state,
            verbose=False,
        )
        rmse, mae, elapsed_seconds = evaluate_algo(algo, trainset, testset)
        svdpp_result = {
            "algorithm": "SVDpp",
            "n_factors": args.svdpp_n_factors,
            "n_epochs": args.svdpp_n_epochs,
            "lr_all": args.lr_all,
            "reg_all": svdpp_reg_all,
            "rmse": rmse,
            "mae": mae,
            "elapsed_seconds": elapsed_seconds,
        }
        payload["svdpp"] = svdpp_result
        if rmse < payload["best"]["rmse"]:
            payload["best"] = svdpp_result
        payload["target_met"] = bool(payload["best"]["rmse"] < args.target_rmse)
        write_results(args.output, payload)
        print(f"SVDpp: RMSE={rmse:.4f}, MAE={mae:.4f}, elapsed={elapsed_seconds:.1f}s", flush=True)
    elif args.run_svdpp:
        print("Skipping SVDpp because SVD grid already met target.", flush=True)

    print(
        f"Final best: {payload['best']['algorithm']} RMSE={payload['best']['rmse']:.4f}, "
        f"target_met={payload['target_met']}",
        flush=True,
    )
    print(f"Saved tuning results to {args.output}", flush=True)


if __name__ == "__main__":
    main()
