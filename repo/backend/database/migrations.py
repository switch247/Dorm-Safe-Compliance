"""Versioned migration runner for SQLite.

SQLite has limited ALTER TABLE support, so we use a simple
version-based migration system instead of Alembic.
"""
from backend.extensions import db
from backend.logging import get_logger

logger = get_logger('migrations')


def run_migrations():
    """Run all pending migrations."""
    _ensure_version_table()
    current = _get_version()
    logger.info(f'[migrations][check] Current schema version: {current}')

    migrations = _get_migrations()
    pending = [(v, fn) for v, fn in migrations if v > current]

    if not pending:
        logger.info('[migrations][check] Schema is up to date')
        return

    for version, migrate_fn in pending:
        logger.info(f'[migrations][run] Applying migration {version}...')
        migrate_fn()
        _set_version(version)
        logger.info(f'[migrations][run] Migration {version} applied')

    logger.info(f'[migrations][done] Schema updated to version {pending[-1][0]}')


def _ensure_version_table():
    db.session.execute(db.text("""
        CREATE TABLE IF NOT EXISTS schema_version (
            version INTEGER PRIMARY KEY
        )
    """))
    db.session.commit()


def _get_version():
    result = db.session.execute(db.text("SELECT MAX(version) FROM schema_version"))
    row = result.fetchone()
    return row[0] if row and row[0] else 0


def _set_version(version):
    db.session.execute(db.text("INSERT INTO schema_version (version) VALUES (:v)"),
                       {'v': version})
    db.session.commit()


def _get_migrations():
    return [
        (1, _migration_001_initial_schema),
    ]


def _migration_001_initial_schema():
    """Create all tables using SQLAlchemy metadata."""
    import backend.models  # noqa: F401 — ensure all models are registered
    db.create_all()
    db.session.commit()
