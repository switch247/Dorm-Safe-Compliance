"""
DormSafe entrypoint — replaces entrypoint.sh with a pure-Python bootstrap.
Handles encryption key generation, database migrations, and seed data.
"""
import os
import sys
import subprocess


def main():
    print('[entrypoint] DormSafe bootstrap starting...')

    _ensure_directories()
    _ensure_encryption_key()
    _run_migrations_and_seed()

    print('[entrypoint] Bootstrap complete. Launching application...')

    # Execute the CMD passed by Docker (e.g. gunicorn)
    if len(sys.argv) > 1:
        os.execvp(sys.argv[1], sys.argv[1:])
    else:
        # Default: run gunicorn
        os.execvp('gunicorn', [
            'gunicorn', '-w', '2', '-b', '0.0.0.0:5000', 'backend.wsgi:app'
        ])


def _ensure_directories():
    """Create required data directories if they don't exist."""
    paths = [
        os.environ.get('ATTACHMENT_PATH', '/data/attachments'),
        os.environ.get('BACKUP_PATH', '/data/backups'),
    ]
    key_path = os.environ.get('ENCRYPTION_KEY_PATH', '/data/keys/app.key')
    key_dir = os.path.dirname(key_path)
    if key_dir:
        paths.append(key_dir)

    db_path = os.environ.get('DATABASE_PATH', '/data/dormsafe.db')
    db_dir = os.path.dirname(db_path)
    if db_dir:
        paths.append(db_dir)

    for path in paths:
        if path and not os.path.exists(path):
            os.makedirs(path, exist_ok=True)
            print(f'[entrypoint][dirs] Created directory: {path}')


def _ensure_encryption_key():
    """Generate AES-256 encryption key if it doesn't exist."""
    key_path = os.environ.get('ENCRYPTION_KEY_PATH', '/data/keys/app.key')

    if key_path == ':memory:':
        print('[entrypoint][key] In-memory key mode (test config), skipping.')
        return

    if os.path.exists(key_path):
        print(f'[entrypoint][key] Encryption key already exists at {key_path}')
        return

    from cryptography.fernet import Fernet

    key = Fernet.generate_key()
    os.makedirs(os.path.dirname(key_path), exist_ok=True)
    with open(key_path, 'wb') as f:
        f.write(key)
    print(f'[entrypoint][key] Generated new AES-256 encryption key at {key_path}')


def _run_migrations_and_seed():
    """Initialize the database schema and seed demo data."""
    print('[entrypoint][db] Running database migrations...')

    from backend.app import create_app

    app = create_app()
    with app.app_context():
        from backend.database.migrations import run_migrations
        run_migrations()

        from backend.database.seed import seed_if_empty
        seed_if_empty()

    print('[entrypoint][db] Database ready.')


if __name__ == '__main__':
    main()
