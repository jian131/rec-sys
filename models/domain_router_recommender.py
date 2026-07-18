from __future__ import annotations

import argparse
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

from content_engine import ContentEngine


ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "models" / "model_weights"
ANIME_MODEL_PATH = MODEL_DIR / "svd_anime.pkl"
MOVIE_MODEL_PATH = MODEL_DIR / "svd_movie.pkl"


def create_db_engine():
    load_dotenv(ROOT / ".env")
    db_url = os.getenv("POSTGRES_URL")
    if not db_url:
        raise SystemExit("[ERROR] POSTGRES_URL is not configured in .env")
    return create_engine(db_url, pool_pre_ping=True)


def normalize_rating(score: float, minimum: float = 1.0, maximum: float = 10.0) -> float:
    value = (float(score) - minimum) / (maximum - minimum)
    return max(0.0, min(1.0, value))


def title_type_to_domain(title_type: str | None) -> str | None:
    if title_type == "ANIME":
        return "anime"
    if title_type == "MOVIE":
        return "movie"
    return None


def username_to_domain(username: str | None) -> str | None:
    if not username:
        return None
    if username.startswith("mal_user_"):
        return "anime"
    if username.startswith("ml25m_user_"):
        return "movie"
    return None


def domain_to_title_type(domain: str | None) -> str | None:
    if domain == "anime":
        return "ANIME"
    if domain == "movie":
        return "MOVIE"
    return None


def domain_label(domain: str | None) -> str:
    return {"anime": "anime", "movie": "movie", "all": "all"}.get(domain or "all", "all")


@dataclass
class UserContext:
    user_id: int | None
    username: str | None
    domain: str | None
    known: bool


@dataclass
class TitleContext:
    title_id: int
    primary_title: str
    title_type: str
    domain: str | None
    popularity_score: float | None


class DomainRouterRecommender:
    def __init__(self, content_engine: ContentEngine, anime_svd, movie_svd):
        self.engine = create_db_engine()
        self.content_engine = content_engine
        self.anime_svd = anime_svd
        self.movie_svd = movie_svd
        self.content_title_ids = {
            int(row.title_id) for row in content_engine.titles[["title_id"]].itertuples(index=False)
        }
        self.content_title_types = {
            int(row.title_id): str(row.title_type)
            for row in content_engine.titles[["title_id", "title_type"]].itertuples(index=False)
        }

    @classmethod
    def build(
        cls,
        anime_model_path: Path = ANIME_MODEL_PATH,
        movie_model_path: Path = MOVIE_MODEL_PATH,
    ) -> "DomainRouterRecommender":
        try:
            from surprise import dump
        except ImportError as exc:
            raise SystemExit(
                "[ERROR] scikit-surprise is not installed. Use the Python 3.12 environment."
            ) from exc

        if not anime_model_path.exists():
            raise SystemExit(f"[ERROR] Missing anime SVD model: {anime_model_path}")
        if not movie_model_path.exists():
            raise SystemExit(f"[ERROR] Missing movie SVD model: {movie_model_path}")

        _, anime_svd = dump.load(str(anime_model_path))
        _, movie_svd = dump.load(str(movie_model_path))
        return cls(content_engine=ContentEngine.build(), anime_svd=anime_svd, movie_svd=movie_svd)

    def resolve_user(self, user_key: str | int | None) -> UserContext:
        if user_key is None:
            return UserContext(user_id=None, username=None, domain=None, known=False)

        key = str(user_key)
        if key.isdigit():
            where_clause = "user_id = :value"
            value = int(key)
        else:
            where_clause = "username = :value"
            value = key

        with self.engine.connect() as conn:
            row = conn.execute(
                text(f"SELECT user_id, username FROM dim_users WHERE {where_clause} LIMIT 1"),
                {"value": value},
            ).mappings().first()

        if row:
            username = str(row["username"])
            return UserContext(
                user_id=int(row["user_id"]),
                username=username,
                domain=username_to_domain(username),
                known=True,
            )

        return UserContext(
            user_id=None,
            username=key,
            domain=username_to_domain(key),
            known=False,
        )

    def sample_user_key(self, domain: str | None = None) -> str:
        if domain == "movie":
            pattern = "ml25m_user_%"
        elif domain == "anime":
            pattern = "mal_user_%"
        else:
            pattern = "%"
        with self.engine.connect() as conn:
            row = conn.execute(
                text(
                    """
                    SELECT du.username
                    FROM dim_users du
                    JOIN fact_ratings fr ON fr.user_id = du.user_id
                    WHERE du.username LIKE :pattern
                    GROUP BY du.username
                    ORDER BY COUNT(*) DESC, du.username
                    LIMIT 1
                    """
                ),
                {"pattern": pattern},
            ).first()
        if not row:
            raise ValueError(f"No sample user found for domain={domain}")
        return str(row[0])

    def get_title(self, title_id: int) -> TitleContext:
        with self.engine.connect() as conn:
            row = conn.execute(
                text(
                    """
                    SELECT title_id, primary_title, title_type, popularity_score
                    FROM dim_titles
                    WHERE title_id = :title_id
                    """
                ),
                {"title_id": int(title_id)},
            ).mappings().first()
        if not row:
            raise ValueError(f"title_id={title_id} not found")
        return TitleContext(
            title_id=int(row["title_id"]),
            primary_title=str(row["primary_title"]),
            title_type=str(row["title_type"]),
            domain=title_type_to_domain(str(row["title_type"])),
            popularity_score=None if row["popularity_score"] is None else float(row["popularity_score"]),
        )

    def sample_seed_title(self, domain: str | None = None) -> int:
        title_type = domain_to_title_type(domain)
        where = "WHERE dt.title_type = :title_type" if title_type else ""
        params = {"title_type": title_type} if title_type else {}
        with self.engine.connect() as conn:
            row = conn.execute(
                text(
                    f"""
                    SELECT dt.title_id
                    FROM dim_titles dt
                    JOIN fact_ratings fr ON fr.title_id = dt.title_id
                    {where}
                    GROUP BY dt.title_id
                    ORDER BY COUNT(*) DESC, dt.title_id
                    LIMIT 1
                    """
                ),
                params,
            ).first()
        if not row:
            raise ValueError(f"No seed title found for domain={domain}")
        return int(row[0])

    def get_seen_title_ids(self, user_id: int | None) -> set[int]:
        if user_id is None:
            return set()
        with self.engine.connect() as conn:
            rows = conn.execute(
                text("SELECT title_id FROM fact_ratings WHERE user_id = :user_id"),
                {"user_id": int(user_id)},
            ).scalars()
            return {int(row) for row in rows}

    def get_top_seed_for_user(self, user_id: int, target_domain: str | None) -> int | None:
        title_type = domain_to_title_type(target_domain)
        type_filter = "AND dt.title_type = :title_type" if title_type else ""
        params = {"user_id": int(user_id), "title_type": title_type}
        with self.engine.connect() as conn:
            row = conn.execute(
                text(
                    f"""
                    SELECT fr.title_id
                    FROM fact_ratings fr
                    JOIN dim_titles dt ON dt.title_id = fr.title_id
                    WHERE fr.user_id = :user_id
                      {type_filter}
                    ORDER BY fr.rating_score DESC, fr.rating_id DESC
                    LIMIT 1
                    """
                ),
                params,
            ).first()
        return None if not row else int(row[0])

    def popularity_candidates(
        self,
        target_domain: str | None,
        limit: int,
        exclude_seen: set[int] | None = None,
        restrict_to_content: bool = True,
    ) -> list[dict]:
        exclude_seen = exclude_seen or set()
        title_type = domain_to_title_type(target_domain)
        where = ["fr.rating_score IS NOT NULL"]
        params = {"limit": int(max(limit, 1))}
        if title_type:
            where.append("dt.title_type = :title_type")
            params["title_type"] = title_type
        where_sql = " AND ".join(where)

        with self.engine.connect() as conn:
            rows = conn.execute(
                text(
                    f"""
                    SELECT dt.title_id,
                           dt.primary_title,
                           dt.title_type,
                           AVG(fr.rating_score) AS avg_rating,
                           COUNT(*) AS rating_count,
                           COALESCE(dt.popularity_score, 0) AS popularity_score
                    FROM fact_ratings fr
                    JOIN dim_titles dt ON dt.title_id = fr.title_id
                    WHERE {where_sql}
                    GROUP BY dt.title_id, dt.primary_title, dt.title_type, dt.popularity_score
                    ORDER BY COUNT(*) DESC, AVG(fr.rating_score) DESC, dt.title_id
                    LIMIT :limit
                    """
                ),
                params,
            ).mappings().all()

        candidates: list[dict] = []
        for row in rows:
            title_id = int(row["title_id"])
            if title_id in exclude_seen:
                continue
            if restrict_to_content and title_id not in self.content_title_ids:
                continue
            avg_rating = float(row["avg_rating"])
            rating_count = int(row["rating_count"])
            popularity_norm = min(1.0, rating_count / 1000.0)
            score = 0.65 * normalize_rating(avg_rating) + 0.35 * popularity_norm
            candidates.append(
                {
                    "title_id": title_id,
                    "primary_title": str(row["primary_title"]),
                    "title_type": str(row["title_type"]),
                    "content_score": 0.0,
                    "popularity_score": float(score),
                    "rating_count": rating_count,
                    "avg_rating": avg_rating,
                }
            )
        return candidates

    def model_for_domain(self, domain: str | None):
        if domain == "anime":
            return self.anime_svd
        if domain == "movie":
            return self.movie_svd
        return None

    def score_svd(self, model, user_id: int, title_id: int) -> tuple[float, float]:
        prediction = model.predict(str(user_id), str(title_id))
        return float(prediction.est), normalize_rating(float(prediction.est))

    def resolve_target_domain(
        self,
        target_domain: str,
        user_domain: str | None = None,
        seed_domain: str | None = None,
    ) -> str | None:
        if target_domain == "auto":
            return seed_domain or user_domain
        if target_domain == "same":
            return seed_domain or user_domain
        if target_domain in {"anime", "movie"}:
            return target_domain
        if target_domain == "all":
            return None
        return None

    def content_candidates(
        self,
        seed_title_id: int,
        top_n: int,
        target_domain: str | None,
        exclude_seen: set[int],
    ) -> list[dict]:
        try:
            raw = self.content_engine.get_similar_titles(title_id=int(seed_title_id), top_n=max(top_n * 5, 100))
        except ValueError:
            return []

        title_type = domain_to_title_type(target_domain)
        rows: list[dict] = []
        for item in raw:
            title_id = int(item["title_id"])
            if title_id in exclude_seen:
                continue
            if title_type and item["title_type"] != title_type:
                continue
            rows.append(
                {
                    "title_id": title_id,
                    "primary_title": item["primary_title"],
                    "title_type": item["title_type"],
                    "content_score": float(item["content_score"]),
                    "popularity_score": 0.0,
                }
            )
            if len(rows) >= top_n:
                break
        return rows

    def recommend_similar(
        self,
        seed_title_id: int,
        top_n: int = 10,
        target_domain: str = "same",
    ) -> list[dict]:
        seed = self.get_title(seed_title_id)
        resolved_domain = self.resolve_target_domain(target_domain, seed_domain=seed.domain)
        candidates = self.content_candidates(
            seed_title_id=seed.title_id,
            top_n=top_n,
            target_domain=resolved_domain,
            exclude_seen={seed.title_id},
        )
        if not candidates:
            candidates = self.popularity_candidates(resolved_domain, limit=top_n * 5, exclude_seen={seed.title_id})

        results = []
        for candidate in candidates[:top_n]:
            score = float(candidate.get("content_score") or candidate.get("popularity_score") or 0.0)
            results.append(
                {
                    "title_id": candidate["title_id"],
                    "primary_title": candidate["primary_title"],
                    "title_type": candidate["title_type"],
                    "score": score,
                    "score_source": "content",
                    "explanation": f"Similar to seed {seed.title_id}; target_domain={domain_label(resolved_domain)}",
                }
            )
        return results

    def recommend_for_user(
        self,
        user_key: str | int,
        top_n: int = 10,
        domain: str = "auto",
    ) -> list[dict]:
        user = self.resolve_user(user_key)
        resolved_domain = self.resolve_target_domain(domain, user_domain=user.domain)
        seen = self.get_seen_title_ids(user.user_id)
        model = self.model_for_domain(resolved_domain if user.domain == resolved_domain else None)
        candidates = self.popularity_candidates(
            target_domain=resolved_domain,
            limit=max(top_n * 20, 200),
            exclude_seen=seen,
        )

        results = []
        for candidate in candidates:
            score_source = "popularity"
            score = float(candidate["popularity_score"])
            svd_raw = None
            if user.known and user.user_id is not None and model is not None:
                svd_raw, svd_score = self.score_svd(model, user.user_id, int(candidate["title_id"]))
                score = svd_score
                score_source = f"{resolved_domain}_svd"
            results.append(
                {
                    "title_id": int(candidate["title_id"]),
                    "primary_title": candidate["primary_title"],
                    "title_type": candidate["title_type"],
                    "score": float(score),
                    "score_source": score_source,
                    "svd_raw": svd_raw,
                    "explanation": (
                        f"{'Known' if user.known else 'Cold-start'} user; "
                        f"user_domain={domain_label(user.domain)}, target_domain={domain_label(resolved_domain)}"
                    ),
                }
            )

        results.sort(key=lambda item: item["score"], reverse=True)
        return results[:top_n]

    def recommend_hybrid(
        self,
        user_key: str | int | None,
        seed_title_id: int | None = None,
        top_n: int = 10,
        alpha: float = 0.7,
        target_domain: str = "auto",
    ) -> list[dict]:
        if not 0 <= alpha <= 1:
            raise ValueError("alpha must be between 0 and 1")

        user = self.resolve_user(user_key)
        if seed_title_id is None and user.known and user.user_id is not None:
            resolved_for_seed = self.resolve_target_domain(target_domain, user_domain=user.domain)
            seed_title_id = self.get_top_seed_for_user(user.user_id, resolved_for_seed)
        if seed_title_id is None:
            return self.recommend_for_user(user_key or "", top_n=top_n, domain=target_domain)

        seed = self.get_title(seed_title_id)
        resolved_domain = self.resolve_target_domain(
            target_domain,
            user_domain=user.domain,
            seed_domain=seed.domain,
        )
        seen = self.get_seen_title_ids(user.user_id)
        seen.add(int(seed_title_id))
        candidates = self.content_candidates(
            seed_title_id=int(seed_title_id),
            top_n=max(top_n * 20, 200),
            target_domain=resolved_domain,
            exclude_seen=seen,
        )
        if not candidates:
            candidates = self.popularity_candidates(
                target_domain=resolved_domain,
                limit=max(top_n * 20, 200),
                exclude_seen=seen,
            )

        use_svd = user.known and user.user_id is not None and user.domain == resolved_domain
        model = self.model_for_domain(resolved_domain) if use_svd else None
        results = []
        for candidate in candidates:
            content_score = float(candidate.get("content_score") or candidate.get("popularity_score") or 0.0)
            svd_raw = None
            svd_score = None
            if model is not None:
                svd_raw, svd_score = self.score_svd(model, user.user_id, int(candidate["title_id"]))
                score = alpha * svd_score + (1 - alpha) * content_score
                score_source = "hybrid"
                explanation = (
                    f"Domain matched; {domain_label(resolved_domain)} SVD + content, alpha={alpha:g}"
                )
            else:
                score = content_score
                score_source = "content"
                explanation = (
                    f"SVD skipped; user_domain={domain_label(user.domain)}, "
                    f"target_domain={domain_label(resolved_domain)}"
                )
            results.append(
                {
                    "title_id": int(candidate["title_id"]),
                    "primary_title": candidate["primary_title"],
                    "title_type": candidate["title_type"],
                    "score": float(score),
                    "score_source": score_source,
                    "svd_raw": svd_raw,
                    "svd_score": svd_score,
                    "content_score": content_score,
                    "seed_title_id": int(seed_title_id),
                    "explanation": explanation,
                }
            )

        results.sort(key=lambda item: item["score"], reverse=True)
        return results[:top_n]


def print_rows(rows: list[dict]) -> None:
    print("title_id\ttitle_type\tscore\tscore_source\tprimary_title\texplanation")
    for row in rows:
        print(
            f"{row['title_id']}\t{row['title_type']}\t{row['score']:.4f}\t"
            f"{row['score_source']}\t{row['primary_title']}\t{row['explanation']}"
        )


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Run domain-aware HybridRec recommendations")
    parser.add_argument("--mode", choices=["hybrid", "user", "similar"], default="hybrid")
    parser.add_argument("--user-key", default=None)
    parser.add_argument("--seed-title-id", type=int, default=None)
    parser.add_argument("--top-n", type=int, default=10)
    parser.add_argument("--alpha", type=float, default=0.7)
    parser.add_argument("--target-domain", choices=["auto", "same", "anime", "movie", "all"], default="auto")
    args = parser.parse_args()

    recommender = DomainRouterRecommender.build()

    user_key = args.user_key
    if user_key:
        user = recommender.resolve_user(user_key)
        if not user.known:
            inferred = username_to_domain(user_key)
            replacement = recommender.sample_user_key(inferred)
            print(f"[WARN] user_key={user_key} not found; using sample user {replacement}", flush=True)
            user_key = replacement

    seed_title_id = args.seed_title_id
    if seed_title_id is not None:
        try:
            recommender.get_title(seed_title_id)
        except ValueError:
            replacement = recommender.sample_seed_title()
            print(f"[WARN] seed_title_id={seed_title_id} not found; using sample title {replacement}", flush=True)
            seed_title_id = replacement

    if args.mode == "similar" or (user_key is None and seed_title_id is not None):
        seed_title_id = seed_title_id or recommender.sample_seed_title()
        rows = recommender.recommend_similar(
            seed_title_id=seed_title_id,
            top_n=args.top_n,
            target_domain=args.target_domain if args.target_domain != "auto" else "same",
        )
    elif args.mode == "user" or seed_title_id is None:
        user_key = user_key or recommender.sample_user_key()
        rows = recommender.recommend_for_user(
            user_key=user_key,
            top_n=args.top_n,
            domain=args.target_domain,
        )
    else:
        rows = recommender.recommend_hybrid(
            user_key=user_key,
            seed_title_id=seed_title_id,
            top_n=args.top_n,
            alpha=args.alpha,
            target_domain=args.target_domain,
        )

    print_rows(rows)


if __name__ == "__main__":
    main()
