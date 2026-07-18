# Database Migrations

This folder contains additive SQL migrations for HybridRec.

## Safety Rules

- Do not run migrations before taking a backup.
- Do not run destructive commands such as `DROP TABLE`, `TRUNCATE`, or broad `DELETE` unless a separate rollback plan is approved.
- Use `psql` with the same `POSTGRES_URL` used by the application.
- Run read-only checks before and after applying any migration.

## Backup Before Migration

PowerShell example:

```powershell
$env:PGPASSWORD = "admin123"
pg_dump -h localhost -p 5432 -U admin -d anime_db -F c -f backups\hybridrec_before_migration.dump
```

Adjust host, user, database, and password to match your local `.env`. Do not commit backups or secrets.

## Apply Migration

```powershell
psql "$env:POSTGRES_URL" -f db\migrations\20260530_add_llm_and_evaluation_tracking.sql
```

Alternative when `POSTGRES_URL` is not exported:

```powershell
$env:POSTGRES_URL = "postgresql://admin:admin123@localhost:5432/anime_db"
psql "$env:POSTGRES_URL" -f db\migrations\20260530_add_llm_and_evaluation_tracking.sql
```

## Verify Migration

```sql
SELECT table_name
FROM information_schema.tables
WHERE table_name IN ('title_descriptions_vi', 'evaluation_runs')
ORDER BY table_name;

SELECT table_name
FROM information_schema.views
WHERE table_name = 'dim_titles_with_description_vi';

SELECT column_name, data_type
FROM information_schema.columns
WHERE table_name = 'title_descriptions_vi'
ORDER BY ordinal_position;

SELECT column_name, data_type
FROM information_schema.columns
WHERE table_name = 'evaluation_runs'
ORDER BY ordinal_position;
```

## Rollback Guidance

This migration is additive. A rollback should normally be unnecessary for MVP work. If rollback is required, export any persisted rows first and get explicit approval before dropping support tables or views.
