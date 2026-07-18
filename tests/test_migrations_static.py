from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MIGRATION = ROOT / "db" / "migrations" / "20260530_add_llm_and_evaluation_tracking.sql"


def test_migration_exists():
    assert MIGRATION.exists()


def test_migration_has_expected_additive_objects():
    sql = MIGRATION.read_text(encoding="utf-8").lower()
    assert "create table if not exists evaluation_runs".lower() in sql
    assert "create table if not exists title_descriptions_vi".lower() in sql
    assert "create or replace view dim_titles_with_description_vi".lower() in sql


def test_migration_has_no_destructive_statements():
    sql = MIGRATION.read_text(encoding="utf-8").lower()
    forbidden = ["drop table", "truncate", "delete from"]
    found = [statement for statement in forbidden if statement in sql]
    assert not found, f"Migration contains destructive statements: {found}"
