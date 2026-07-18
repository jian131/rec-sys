# Scripts Safety Guide

## Safe Checks

```powershell
python scripts\safe_check.py
python etl\audit_movielens25m_mapping.py
```

## Artifact / Persistence Utilities

These do not mutate PostgreSQL unless explicitly run with `--execute` where supported.

```powershell
python models\persist_description_vi_to_db.py
python models\persist_evaluation_runs.py
```

## Heavy Scripts

```powershell
python models\train_svd.py
python models\tune_svd.py
python models\train_domain_svds.py
python models\evaluate.py
python models\evaluate_cohorts.py
python models\evaluate_domain_router.py
```

## External API Scripts

```powershell
python run_etl.py
python etl\patch_missing.py
python models\generate_descriptions.py
python models\batch_translate_descriptions.py
```

## DB-Mutating Scripts

Do not run these without an explicit backup and approval:

```powershell
python run_etl.py
python etl\populate_dates.py
python etl\load_ratings.py
python etl\patch_missing.py
python etl\load_movielens25m_existing_movies.py --execute
python models\persist_description_vi_to_db.py --execute
python models\persist_evaluation_runs.py --execute
```
