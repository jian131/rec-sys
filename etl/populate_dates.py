from __future__ import annotations

import os
from datetime import date, timedelta

from dotenv import load_dotenv
from sqlalchemy import create_engine, text


START_DATE = date(2015, 1, 1)
END_DATE = date(2026, 12, 31)


INSERT_SQL = text("""
    INSERT INTO dim_dates (full_date, year, month, quarter, day_of_week)
    VALUES (:full_date, :year, :month, :quarter, :day_of_week)
    ON CONFLICT (full_date) DO NOTHING
""")


def iter_dates(start: date, end: date):
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)


def main() -> None:
    load_dotenv()
    db_url = os.getenv("POSTGRES_URL")
    if not db_url:
        raise SystemExit("[ERROR] POSTGRES_URL is not configured in .env")

    engine = create_engine(db_url, pool_pre_ping=True)
    rows = [
        {
            "full_date": d,
            "year": d.year,
            "month": d.month,
            "quarter": ((d.month - 1) // 3) + 1,
            "day_of_week": d.isoweekday(),
        }
        for d in iter_dates(START_DATE, END_DATE)
    ]

    with engine.begin() as conn:
        before = conn.execute(text("SELECT COUNT(*) FROM dim_dates")).scalar()
        conn.execute(INSERT_SQL, rows)
        after = conn.execute(text("SELECT COUNT(*) FROM dim_dates")).scalar()

    print(
        f"dim_dates populated: {after - before} inserted, {after} total "
        f"({START_DATE.isoformat()} to {END_DATE.isoformat()})"
    )


if __name__ == "__main__":
    main()
