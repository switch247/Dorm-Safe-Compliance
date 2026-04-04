"""
Clean Config Module — Single source of truth for all environment configuration.
This is the ONLY module allowed to access os.environ directly.
"""
import os

_db_path = os.environ.get('DATABASE_PATH', os.path.join(os.getcwd(), 'data', 'dormsafe.db'))


class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
    DATABASE_PATH = _db_path
    SQLALCHEMY_DATABASE_URI = f'sqlite:///{_db_path}'
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    ENCRYPTION_KEY_PATH = os.environ.get(
        'ENCRYPTION_KEY_PATH',
        os.path.join(os.getcwd(), 'data', 'keys', 'app.key'),
    )
    ATTACHMENT_PATH = os.environ.get(
        'ATTACHMENT_PATH',
        os.path.join(os.getcwd(), 'data', 'attachments'),
    )
    # All sub-directories derive from ATTACHMENT_PATH for unified storage
    EVIDENCE_UPLOAD_DIR = os.path.join(
        os.environ.get('ATTACHMENT_PATH', os.path.join(os.getcwd(), 'data', 'attachments')),
        'evidence',
    )
    INSPECTION_UPLOAD_DIR = os.path.join(
        os.environ.get('ATTACHMENT_PATH', os.path.join(os.getcwd(), 'data', 'attachments')),
        'inspections',
    )
    BACKUP_PATH = os.environ.get(
        'BACKUP_PATH',
        os.path.join(os.getcwd(), 'data', 'backups'),
    )

    BCRYPT_ROUNDS = int(os.environ.get('BCRYPT_ROUNDS', '12'))
    SESSION_IDLE_TIMEOUT = int(os.environ.get('SESSION_IDLE_TIMEOUT', '1800'))
    SESSION_ABSOLUTE_TIMEOUT = int(os.environ.get('SESSION_ABSOLUTE_TIMEOUT', '43200'))
    LOCKOUT_ATTEMPTS = int(os.environ.get('LOCKOUT_ATTEMPTS', '5'))
    LOCKOUT_DURATION = int(os.environ.get('LOCKOUT_DURATION', '900'))

    DEFAULT_PASS_THRESHOLD = int(os.environ.get('DEFAULT_PASS_THRESHOLD', '85'))
    DEFAULT_REMEDIATION_HOURS = int(os.environ.get('DEFAULT_REMEDIATION_HOURS', '72'))

    ENABLE_TLS = os.environ.get('ENABLE_TLS', 'false').lower() == 'true'
    LOG_LEVEL = os.environ.get('LOG_LEVEL', 'INFO')
    FLASK_ENV = os.environ.get('FLASK_ENV', 'production')

    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB upload limit


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    DATABASE_PATH = ':memory:'
    BCRYPT_ROUNDS = 4
    SECRET_KEY = 'test-secret-key'
    ENCRYPTION_KEY_PATH = ':memory:'
    WTF_CSRF_ENABLED = False
