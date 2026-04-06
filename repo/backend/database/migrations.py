"""Versioned migration runner for SQLite.

SQLite has limited ALTER TABLE support, so we use a simple
version-based migration system instead of Alembic.

Each migration is a numbered Python function containing raw SQL.
On startup, the runner compares the current schema version against
the migration list and executes any pending migrations sequentially.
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
    """Return ordered list of (version, callable) migration pairs."""
    return [
        (1, _migration_001_initial_schema),
        (2, _migration_002_risk_entity_linkage),
        (3, _migration_003_finance_fields),
        (4, _migration_004_tenant_username_constraint),
        (5, _migration_005_rollcall_reasons_table),
        (6, _migration_006_finance_dedup_hash),
        (7, _migration_007_finance_effective_date),
        (8, _migration_008_encrypt_legacy_evidence),
    ]


# ---------------------------------------------------------------------------
# Migration 001: Initial schema (full create)
# ---------------------------------------------------------------------------

def _migration_001_initial_schema():
    """Create all tables from SQLAlchemy model metadata."""
    import backend.models  # noqa: F401
    db.create_all()
    db.session.commit()


# ---------------------------------------------------------------------------
# Migration 002: Add entity linkage columns to risk_event
# ---------------------------------------------------------------------------

def _migration_002_risk_entity_linkage():
    """Add room_id, member_id, club_id FK columns to risk_event table."""
    _add_column_if_missing('risk_event', 'room_id', 'VARCHAR(36)')
    _add_column_if_missing('risk_event', 'member_id', 'VARCHAR(36)')
    _add_column_if_missing('risk_event', 'club_id', 'VARCHAR(36)')
    db.session.commit()


# ---------------------------------------------------------------------------
# Migration 003: Add receipt_method, is_abnormal to ledger_entry
# ---------------------------------------------------------------------------

def _migration_003_finance_fields():
    """Add receipt_method, is_abnormal, abnormal_reason to ledger_entry."""
    _add_column_if_missing('ledger_entry', 'receipt_method', 'VARCHAR(30)')
    _add_column_if_missing('ledger_entry', 'is_abnormal', 'BOOLEAN DEFAULT 0')
    _add_column_if_missing('ledger_entry', 'abnormal_reason', 'VARCHAR(200)')
    db.session.commit()


# ---------------------------------------------------------------------------
# Migration 004: Change username unique constraint to tenant-scoped
# ---------------------------------------------------------------------------

def _migration_004_tenant_username_constraint():
    """SQLite doesn't support DROP CONSTRAINT, so we create an index instead.

    The model already declares UniqueConstraint('tenant_id', 'username').
    For existing databases where the global unique index on username exists,
    we create a composite index that SQLite can enforce going forward.
    """
    try:
        db.session.execute(db.text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_tenant_username "
            "ON user (tenant_id, username)"
        ))
    except Exception as e:
        logger.warning(f'[migrations][004] Index may already exist: {e}')
    db.session.commit()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _migration_005_rollcall_reasons_table():
    """Create roll_call_reason table for configurable absence reasons."""
    db.session.execute(db.text("""
        CREATE TABLE IF NOT EXISTS roll_call_reason (
            id VARCHAR(36) PRIMARY KEY,
            tenant_id VARCHAR(36) NOT NULL REFERENCES organization(id),
            code VARCHAR(50) NOT NULL,
            label VARCHAR(100) NOT NULL,
            is_active BOOLEAN DEFAULT 1 NOT NULL,
            sort_order INTEGER DEFAULT 0,
            created_at DATETIME,
            updated_at DATETIME,
            is_deleted BOOLEAN DEFAULT 0 NOT NULL,
            UNIQUE(tenant_id, code)
        )
    """))
    db.session.commit()
    logger.info('[migrations][005] Created roll_call_reason table')


def _migration_006_finance_dedup_hash():
    """Add dedup_hash column with unique constraint to ledger_entry."""
    _add_column_if_missing('ledger_entry', 'dedup_hash', 'VARCHAR(64)')
    try:
        db.session.execute(db.text(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_ledger_dedup "
            "ON ledger_entry (tenant_id, dedup_hash)"
        ))
    except Exception as e:
        logger.warning(f'[migrations][006] Index may already exist: {e}')
    db.session.commit()
    logger.info('[migrations][006] Added ledger_entry.dedup_hash with unique index')


def _migration_007_finance_effective_date():
    """Add effective_date column to ledger_entry for backdate detection."""
    _add_column_if_missing('ledger_entry', 'effective_date', 'DATE')
    db.session.commit()
    logger.info('[migrations][007] Added ledger_entry.effective_date')


def _migration_008_encrypt_legacy_evidence():
    """Encrypt any plaintext evidence metadata rows left by older seeds."""
    from backend.services.encryption_service import encrypt, decrypt
    rows = db.session.execute(db.text(
        "SELECT id, file_name, file_path, content_type, sha256_hash "
        "FROM evidence_attachment"
    )).fetchall()
    migrated = 0
    for row in rows:
        rid, fn, fp, ct, sh = row
        # Check if already encrypted (Fernet tokens start with 'gAAAAA')
        if fn and not fn.startswith('gAAAAA'):
            db.session.execute(db.text(
                "UPDATE evidence_attachment SET "
                "file_name = :fn, file_path = :fp, content_type = :ct, sha256_hash = :sh "
                "WHERE id = :id"
            ), {
                'fn': encrypt(fn), 'fp': encrypt(fp),
                'ct': encrypt(ct) if ct else ct,
                'sh': encrypt(sh) if sh else sh,
                'id': rid,
            })
            migrated += 1
    db.session.commit()
    logger.info(f'[migrations][008] Encrypted {migrated} legacy evidence rows')


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _add_column_if_missing(table, column, col_type):
    """Add a column to a table if it doesn't already exist (SQLite safe)."""
    try:
        existing = db.session.execute(db.text(f"PRAGMA table_info({table})"))
        columns = [row[1] for row in existing.fetchall()]
        if column not in columns:
            db.session.execute(db.text(
                f"ALTER TABLE {table} ADD COLUMN {column} {col_type}"
            ))
            logger.info(f'[migrations][alter] Added {table}.{column} ({col_type})')
        else:
            logger.info(f'[migrations][skip] {table}.{column} already exists')
    except Exception as e:
        logger.warning(f'[migrations][alter] Failed to add {table}.{column}: {e}')
