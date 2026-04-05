-- HybridRec Star Schema
-- Chạy một lần khi khởi tạo database

-- ─── Dimension: Titles (phim, TV show, anime) ────────────────────────────────
CREATE TABLE IF NOT EXISTS dim_titles (
    title_id        SERIAL PRIMARY KEY,
    source_id       VARCHAR(50)  NOT NULL,
    title_type      VARCHAR(20)  NOT NULL,   -- MOVIE | TV_SHOW | ANIME
    primary_title   VARCHAR(500) NOT NULL,
    genres          JSONB,
    synopsis        TEXT,
    release_date    DATE,
    popularity_score FLOAT,
    poster_url      VARCHAR(500),
    created_at      TIMESTAMP DEFAULT NOW(),
    CONSTRAINT uq_source_type UNIQUE (source_id, title_type)
);

-- ─── Dimension: Users ────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS dim_users (
    user_id    SERIAL PRIMARY KEY,
    username   VARCHAR(200) UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT NOW()
);

-- ─── Dimension: Dates ────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS dim_dates (
    date_id     SERIAL PRIMARY KEY,
    full_date   DATE UNIQUE NOT NULL,
    year        INT,
    month       INT,
    quarter     INT,
    day_of_week INT
);

-- ─── Fact: Ratings ───────────────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS fact_ratings (
    rating_id    SERIAL PRIMARY KEY,
    user_id      INT REFERENCES dim_users(user_id),
    title_id     INT REFERENCES dim_titles(title_id),
    date_id      INT REFERENCES dim_dates(date_id),
    rating_score FLOAT,
    rated_at     TIMESTAMP DEFAULT NOW()
);

-- ─── Indexes ────────────────────────────────────────────────────────────────
CREATE INDEX IF NOT EXISTS idx_titles_type      ON dim_titles(title_type);
CREATE INDEX IF NOT EXISTS idx_titles_source    ON dim_titles(source_id);
CREATE INDEX IF NOT EXISTS idx_ratings_title    ON fact_ratings(title_id);
CREATE INDEX IF NOT EXISTS idx_ratings_user     ON fact_ratings(user_id);
