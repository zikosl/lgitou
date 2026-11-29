"""Apply the numbered SQL files of ``migrations/`` to the database.

Run ``python -m lguitou_api.db.migrate`` from the repository root.

Each file runs once, in its own transaction, together with its row in
``schema_migrations``. An advisory lock makes concurrent runs wait for each
other. Applied files must never be edited: add a new file instead.
"""

import hashlib
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import psycopg

from lguitou_api import config

MIGRATIONS_DIR = Path(__file__).with_name("migrations")
FILE_NAME = re.compile(r"(\d{4})_([a-z0-9_]+)\.sql")
# Arbitrary constant shared by every runner of this project.
ADVISORY_LOCK_KEY = 7_140_265_001


class MigrationError(RuntimeError):
    """The migration files and the database do not agree."""


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    sql: str

    @property
    def checksum(self) -> str:
        return hashlib.sha256(self.sql.encode("utf-8")).hexdigest()


def load_migrations(directory: Path = MIGRATIONS_DIR) -> list[Migration]:
    """Return the migrations in order. Versions must be 1, 2, 3 with no gap."""
    migrations = []
    for path in directory.glob("*.sql"):
        match = FILE_NAME.fullmatch(path.name)
        if match is None:
            raise MigrationError(f"bad migration file name: {path.name}")
        # read_text turns CRLF into LF, so checksums match on every system.
        migrations.append(
            Migration(int(match[1]), match[2], path.read_text(encoding="utf-8"))
        )
    migrations.sort(key=lambda migration: migration.version)

    if not migrations:
        raise MigrationError(f"no migration files in {directory}")
    versions = [migration.version for migration in migrations]
    if versions != list(range(1, len(versions) + 1)):
        raise MigrationError(f"versions must be unique and contiguous from 1: {versions}")
    return migrations


def pending_migrations(
    migrations: list[Migration], applied: dict[int, str]
) -> list[Migration]:
    """Return what is left to apply, given ``{version: checksum}`` from the database."""
    known = {migration.version: migration for migration in migrations}
    for version, checksum in sorted(applied.items()):
        if version not in known:
            raise MigrationError(
                f"the database has migration {version}, which this code does not know"
            )
        if known[version].checksum != checksum:
            raise MigrationError(f"migration {version} was edited after it was applied")

    pending = [migration for migration in migrations if migration.version not in applied]
    if pending and applied and pending[0].version < max(applied):
        raise MigrationError(f"migration {pending[0].version} was skipped earlier")
    return pending


def migrate(
    conn: psycopg.Connection, migrations: list[Migration] | None = None
) -> list[Migration]:
    """Apply pending migrations on an autocommit connection and return them."""
    if not conn.autocommit:
        raise MigrationError("migrate() needs an autocommit connection")
    if migrations is None:
        migrations = load_migrations()

    conn.execute("SELECT pg_advisory_lock(%s)", (ADVISORY_LOCK_KEY,))
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version integer PRIMARY KEY,
                name text NOT NULL,
                checksum text NOT NULL,
                applied_at timestamptz NOT NULL DEFAULT now()
            )
            """
        )
        # Read after taking the lock: another runner may have just finished.
        applied = dict(
            conn.execute("SELECT version, checksum FROM schema_migrations").fetchall()
        )
        pending = pending_migrations(migrations, applied)
        for migration in pending:
            with conn.transaction():
                # No parameters: psycopg then accepts several statements at once.
                conn.execute(migration.sql)
                conn.execute(
                    "INSERT INTO schema_migrations (version, name, checksum) "
                    "VALUES (%s, %s, %s)",
                    (migration.version, migration.name, migration.checksum),
                )
        return pending
    finally:
        # A broken connection has already released the lock.
        if not conn.closed:
            conn.execute("SELECT pg_advisory_unlock(%s)", (ADVISORY_LOCK_KEY,))


def main() -> int:
    try:
        with psycopg.connect(
            config.database_url(), autocommit=True, connect_timeout=10
        ) as conn:
            applied = migrate(conn)
    except (psycopg.Error, OSError, RuntimeError, ValueError) as error:
        print(f"migrate: {error}", file=sys.stderr)
        return 1

    for migration in applied:
        print(f"migrate: applied {migration.version:04d}_{migration.name}")
    if not applied:
        print("migrate: nothing to apply")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
