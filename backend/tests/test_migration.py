"""`alembic upgrade head` must give the same database as docs/schema.sql."""

from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import URL

SCHEMA_FILE = "docs/schema.sql"

# Everything that describes the public schema. Alembic's own version table is left out,
# as are the functions that belong to the btree_gist extension.
CATALOG_QUERIES = {
    "extensions": "SELECT extname FROM pg_extension ORDER BY 1",
    "enums": """
        SELECT t.typname, e.enumlabel
        FROM pg_type t JOIN pg_enum e ON e.enumtypid = t.oid
        ORDER BY t.typname, e.enumsortorder
    """,
    "columns": """
        SELECT c.relname, a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull,
               a.attidentity, a.attgenerated, pg_get_expr(d.adbin, d.adrelid)
        FROM pg_class c
        JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
        LEFT JOIN pg_attrdef d ON d.adrelid = c.oid AND d.adnum = a.attnum
        WHERE c.relnamespace = 'public'::regnamespace AND c.relkind = 'r'
          AND c.relname <> 'alembic_version'
        ORDER BY c.relname, a.attnum
    """,
    "constraints": """
        SELECT c.relname, n.conname, pg_get_constraintdef(n.oid)
        FROM pg_constraint n JOIN pg_class c ON c.oid = n.conrelid
        WHERE n.connamespace = 'public'::regnamespace AND c.relname <> 'alembic_version'
        ORDER BY c.relname, n.conname
    """,
    "indexes": """
        SELECT tablename, indexname, indexdef FROM pg_indexes
        WHERE schemaname = 'public' AND tablename <> 'alembic_version'
        ORDER BY tablename, indexname
    """,
    "functions": """
        SELECT p.proname, pg_get_functiondef(p.oid) FROM pg_proc p
        WHERE p.pronamespace = 'public'::regnamespace
          AND NOT EXISTS (SELECT 1 FROM pg_depend d WHERE d.objid = p.oid AND d.deptype = 'e')
        ORDER BY 1
    """,
    "triggers": """
        SELECT t.tgname, pg_get_triggerdef(t.oid) FROM pg_trigger t
        JOIN pg_class c ON c.oid = t.tgrelid
        WHERE c.relnamespace = 'public'::regnamespace AND NOT t.tgisinternal
        ORDER BY 1
    """,
    "settings_row": "SELECT * FROM app_settings",
}


def read_catalog(url: URL) -> dict[str, list[tuple[Any, ...]]]:
    engine = create_engine(url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        return {
            name: [tuple(row) for row in connection.exec_driver_sql(query)]
            for name, query in CATALOG_QUERIES.items()
        }


@pytest.fixture(scope="module")
def expected(make_database: Callable[[], URL], repository_root) -> dict:
    url = make_database()
    engine = create_engine(url, isolation_level="AUTOCOMMIT", poolclass=pool.NullPool)
    with engine.connect() as connection:
        connection.exec_driver_sql(
            (repository_root / SCHEMA_FILE).read_text(encoding="utf-8"),
            execution_options={"no_parameters": True},
        )
    return read_catalog(url)


@pytest.fixture(scope="module")
def migrated(migrated_url: URL) -> dict:
    return read_catalog(migrated_url)


@pytest.mark.parametrize("section", CATALOG_QUERIES)
def test_migration_matches_schema_file(section: str, expected: dict, migrated: dict) -> None:
    assert migrated[section] == expected[section]


def test_schema_has_what_the_design_expects(migrated: dict) -> None:
    # Guards against both databases being equally empty.
    assert len({row[0] for row in migrated["columns"]}) == 16
    assert [row[0] for row in migrated["extensions"] if row[0] == "btree_gist"]
    assert [row[0] for row in migrated["triggers"]] == ["trg_audit_append_only"]
    assert len(migrated["settings_row"]) == 1


def test_no_outlets_or_users_are_seeded(migrated_url: URL) -> None:
    engine = create_engine(migrated_url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT count(*) FROM outlets").scalar() == 0
        assert connection.exec_driver_sql("SELECT count(*) FROM users").scalar() == 0


def test_database_server_is_postgres_18(migrated_url: URL) -> None:
    engine = create_engine(migrated_url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        assert connection.dialect.server_version_info[0] == 18
