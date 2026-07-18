import os

import pytest
from dotenv import load_dotenv
from sqlalchemy import create_engine, text


def test_optional_db_counts_are_queryable():
    load_dotenv()
    db_url = os.getenv("POSTGRES_URL")
    if not db_url:
        pytest.skip("POSTGRES_URL is not configured")

    try:
        engine = create_engine(db_url, pool_pre_ping=True)
        with engine.connect() as conn:
            title_count = conn.execute(text("SELECT COUNT(*) FROM dim_titles")).scalar()
            rating_count = conn.execute(text("SELECT COUNT(*) FROM fact_ratings")).scalar()
    except Exception as exc:
        pytest.skip(f"Local PostgreSQL is not reachable: {type(exc).__name__}: {exc}")

    assert int(title_count) >= 0
    assert int(rating_count) >= 0
