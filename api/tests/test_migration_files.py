"""Migration files and runner rules. No database needed."""

import re

import pytest

from lguitou_api.db import migrate


def sql_without_comments(text: str) -> str:
    return re.sub(r"--[^\n]*", "", text)


def write(directory, *names):
    for name in names:
        (directory / name).write_text("SELECT 1;\n", encoding="utf-8")


def test_repository_migrations_are_numbered_from_one():
    migrations = migrate.load_migrations()

    assert [m.version for m in migrations] == list(range(1, len(migrations) + 1))
    assert migrations[0].name == "extensions"


def test_first_migration_creates_the_extensions():
    first = migrate.load_migrations()[0].sql

    for extension in ("vector", "pg_trgm", "unaccent"):
        assert f"CREATE EXTENSION IF NOT EXISTS {extension};" in first


@pytest.mark.parametrize("migration", migrate.load_migrations(), ids=lambda m: m.name)
def test_migration_stays_inside_the_runner_transaction(migration):
    statements = sql_without_comments(migration.sql)

    assert not re.search(
        r"(?im)^\s*(begin|commit|rollback|start\s+transaction)(\s+(work|transaction))?\s*;",
        statements,
    )
    assert not re.search(r"(?i)\bconcurrently\b", statements)


def test_order_is_numeric(tmp_path):
    names = [f"{number:04d}_step.sql" for number in range(1, 11)]
    write(tmp_path, *reversed(names))

    versions = [m.version for m in migrate.load_migrations(tmp_path)]

    assert versions == list(range(1, 11))


@pytest.mark.parametrize(
    "names",
    [
        ("1_short.sql",),
        ("0001_Upper.sql",),
        ("0001_a.sql", "0001_b.sql"),
        ("0001_a.sql", "0003_c.sql"),
        ("0002_b.sql",),
        (),
    ],
)
def test_bad_file_sets_are_refused(tmp_path, names):
    write(tmp_path, *names)

    with pytest.raises(migrate.MigrationError):
        migrate.load_migrations(tmp_path)


def test_checksum_ignores_line_ending_style(tmp_path):
    unix, windows = tmp_path / "unix", tmp_path / "windows"
    unix.mkdir()
    windows.mkdir()
    (unix / "0001_a.sql").write_bytes(b"SELECT 1;\nSELECT 2;\n")
    (windows / "0001_a.sql").write_bytes(b"SELECT 1;\r\nSELECT 2;\r\n")

    assert (
        migrate.load_migrations(unix)[0].checksum
        == migrate.load_migrations(windows)[0].checksum
    )


FIRST = migrate.Migration(1, "first", "SELECT 1;")
SECOND = migrate.Migration(2, "second", "SELECT 2;")


def test_pending_lists_only_what_is_missing():
    both = [FIRST, SECOND]

    assert migrate.pending_migrations(both, {}) == both
    assert migrate.pending_migrations(both, {1: FIRST.checksum}) == [SECOND]
    assert (
        migrate.pending_migrations(both, {1: FIRST.checksum, 2: SECOND.checksum}) == []
    )


@pytest.mark.parametrize(
    ("applied", "message"),
    [
        ({1: "0" * 64}, "edited"),
        ({3: "0" * 64}, "does not know"),
        ({2: SECOND.checksum}, "skipped"),
    ],
)
def test_pending_refuses_a_database_that_disagrees(applied, message):
    with pytest.raises(migrate.MigrationError, match=message):
        migrate.pending_migrations([FIRST, SECOND], applied)


def test_search_log_has_no_place_for_a_photo():
    """Adding any column to ``searches`` must be a conscious privacy decision."""
    schema = "\n".join(m.sql for m in migrate.load_migrations())
    body = re.search(r"CREATE TABLE searches \((.*?)\n\);", schema, re.DOTALL)[1]
    columns = set(re.findall(r"(?m)^    ([a-z_]+) ", body))

    assert columns == {
        "id",
        "user_id",
        "device_id",
        "kind",
        "query_text",
        "category_id",
        "best_tier",
        "results_count",
        "counted",
        "created_at",
    }
    assert not re.search(r"(?i)ALTER TABLE searches", schema)
