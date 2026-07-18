from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text


ROOT = Path(__file__).resolve().parents[1]
FALLBACK_TEXT = "Not available due to source API error"
FALLBACK_GENRES = json.dumps([FALLBACK_TEXT])


def create_db_engine():
    load_dotenv(ROOT / ".env")
    db_url = os.getenv("POSTGRES_URL")
    if not db_url:
        raise SystemExit("[ERROR] POSTGRES_URL is not configured in .env")
    return create_engine(db_url, pool_pre_ping=True)


def _genres_to_text(value: str | list | None) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        genres = value
    else:
        try:
            genres = json.loads(value)
        except (TypeError, json.JSONDecodeError):
            genres = [str(value)]
    return " ".join(str(item) for item in genres if item and str(item) != FALLBACK_TEXT)


def load_content_titles() -> pd.DataFrame:
    engine = create_db_engine()
    sql = text(
        """
        SELECT title_id,
               primary_title,
               title_type,
               genres::text AS genres_json,
               synopsis,
               popularity_score
        FROM dim_titles
        WHERE synopsis IS NOT NULL
          AND btrim(synopsis) <> ''
          AND synopsis <> :fallback_text
          AND genres IS NOT NULL
          AND jsonb_array_length(genres) > 0
          AND NOT (genres @> CAST(:fallback_genres AS jsonb))
        ORDER BY title_id
        """
    )
    with engine.connect() as conn:
        titles = pd.read_sql_query(
            sql,
            conn,
            params={"fallback_text": FALLBACK_TEXT, "fallback_genres": FALLBACK_GENRES},
        )

    if titles.empty:
        raise SystemExit("[ERROR] No non-fallback metadata rows found in dim_titles")

    titles["genres_text"] = titles["genres_json"].map(_genres_to_text)
    titles["content_text"] = (
        titles["primary_title"].fillna("")
        + " "
        + titles["genres_text"].fillna("")
        + " "
        + titles["synopsis"].fillna("")
    )
    return titles


@dataclass
class ContentEngine:
    titles: pd.DataFrame
    vectorizer: object
    matrix: object
    row_by_title_id: dict[int, int]

    @classmethod
    def build(cls) -> "ContentEngine":
        from sklearn.feature_extraction.text import TfidfVectorizer

        titles = load_content_titles()
        vectorizer = TfidfVectorizer(
            stop_words="english",
            ngram_range=(1, 2),
            min_df=2,
            max_features=50_000,
        )
        matrix = vectorizer.fit_transform(titles["content_text"])
        row_by_title_id = {int(title_id): row for row, title_id in enumerate(titles["title_id"])}
        print(
            f"Built content matrix: {matrix.shape[0]:,} titles x {matrix.shape[1]:,} features "
            f"(excluded fallback metadata rows)",
            flush=True,
        )
        return cls(titles=titles, vectorizer=vectorizer, matrix=matrix, row_by_title_id=row_by_title_id)

    def get_similar_titles(self, title_id: int, top_n: int = 10) -> list[dict]:
        from sklearn.metrics.pairwise import cosine_similarity

        title_id = int(title_id)
        if title_id not in self.row_by_title_id:
            raise ValueError(f"title_id={title_id} is not in the non-fallback content corpus")

        row_index = self.row_by_title_id[title_id]
        similarities = cosine_similarity(self.matrix[row_index], self.matrix).ravel()
        candidate_indices = similarities.argsort()[::-1]

        results: list[dict] = []
        for idx in candidate_indices:
            candidate_id = int(self.titles.iloc[idx]["title_id"])
            if candidate_id == title_id:
                continue
            results.append(
                {
                    "title_id": candidate_id,
                    "primary_title": self.titles.iloc[idx]["primary_title"],
                    "title_type": self.titles.iloc[idx]["title_type"],
                    "content_score": float(similarities[idx]),
                }
            )
            if len(results) >= top_n:
                break
        return results


def get_similar_titles(title_id: int, top_n: int = 10) -> list[dict]:
    return ContentEngine.build().get_similar_titles(title_id=title_id, top_n=top_n)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Find similar titles by TF-IDF cosine similarity")
    parser.add_argument("--title-id", type=int, required=True)
    parser.add_argument("--top-n", type=int, default=10)
    args = parser.parse_args()

    engine = ContentEngine.build()
    for item in engine.get_similar_titles(args.title_id, args.top_n):
        print(
            f"{item['title_id']}\t{item['title_type']}\t"
            f"{item['content_score']:.4f}\t{item['primary_title']}"
        )


if __name__ == "__main__":
    main()
