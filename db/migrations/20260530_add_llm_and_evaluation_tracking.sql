-- HybridRec stabilization migration
-- Date: 2026-05-30
-- Scope: additive persistence for Vietnamese descriptions and evaluation tracking.
-- Safety: idempotent and additive; no existing rows are removed or overwritten.

BEGIN;

CREATE TABLE IF NOT EXISTS title_descriptions_vi (
    description_id SERIAL PRIMARY KEY,
    title_id INTEGER NOT NULL REFERENCES dim_titles(title_id) ON DELETE CASCADE,
    description_vi TEXT NOT NULL,
    provider VARCHAR(50),
    model VARCHAR(100),
    source_artifact VARCHAR(255),
    generated_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(title_id)
);

CREATE INDEX IF NOT EXISTS idx_title_descriptions_vi_title_id
    ON title_descriptions_vi(title_id);

CREATE INDEX IF NOT EXISTS idx_title_descriptions_vi_provider
    ON title_descriptions_vi(provider);

CREATE OR REPLACE VIEW dim_titles_with_description_vi AS
SELECT
    dt.title_id,
    dt.source_id,
    dt.title_type,
    dt.primary_title,
    dt.genres,
    dt.synopsis,
    tdv.description_vi,
    tdv.provider AS description_vi_provider,
    tdv.model AS description_vi_model,
    tdv.generated_at AS description_vi_generated_at,
    tdv.updated_at AS description_vi_updated_at,
    dt.release_date,
    dt.popularity_score,
    dt.poster_url,
    dt.created_at
FROM dim_titles dt
LEFT JOIN title_descriptions_vi tdv ON tdv.title_id = dt.title_id;

CREATE TABLE IF NOT EXISTS evaluation_runs (
    run_id SERIAL PRIMARY KEY,
    run_name VARCHAR(255) NOT NULL,
    recommender_name VARCHAR(255),
    cohort VARCHAR(100),
    metrics_json JSONB NOT NULL,
    report_path TEXT,
    source_json_path TEXT,
    promoted BOOLEAN DEFAULT FALSE,
    notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_evaluation_runs_run_name
    ON evaluation_runs(run_name);

CREATE INDEX IF NOT EXISTS idx_evaluation_runs_recommender
    ON evaluation_runs(recommender_name);

CREATE INDEX IF NOT EXISTS idx_evaluation_runs_cohort
    ON evaluation_runs(cohort);

CREATE INDEX IF NOT EXISTS idx_evaluation_runs_promoted
    ON evaluation_runs(promoted);

COMMIT;
