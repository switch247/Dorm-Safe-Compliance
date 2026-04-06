"""AES-256 encryption service for sensitive data (2FA secrets, metadata)."""
import os
from cryptography.fernet import Fernet
from flask import current_app
from backend.logging import get_logger

logger = get_logger('encryption')

_fernet_instance = None


def _get_fernet():
    global _fernet_instance
    if _fernet_instance is not None:
        return _fernet_instance

    key_path = current_app.config['ENCRYPTION_KEY_PATH']
    if key_path == ':memory:':
        key = Fernet.generate_key()
    else:
        if not os.path.exists(key_path):
            logger.info('[encryption][keygen] Generating new encryption key')
            os.makedirs(os.path.dirname(key_path), exist_ok=True)
            key = Fernet.generate_key()
            with open(key_path, 'wb') as f:
                f.write(key)
        else:
            with open(key_path, 'rb') as f:
                key = f.read().strip()

    _fernet_instance = Fernet(key)
    return _fernet_instance


def encrypt(plaintext):
    """Encrypt a string and return base64-encoded ciphertext."""
    if not plaintext:
        return None
    f = _get_fernet()
    return f.encrypt(plaintext.encode('utf-8')).decode('utf-8')


def decrypt(ciphertext):
    """Decrypt base64-encoded ciphertext and return plaintext string.

    Safe for legacy data: if the value is not valid Fernet ciphertext
    (e.g. plaintext from older seeds), returns the raw string unchanged.
    """
    if not ciphertext:
        return None
    try:
        f = _get_fernet()
        return f.decrypt(ciphertext.encode('utf-8')).decode('utf-8')
    except Exception:
        # Legacy plaintext — return as-is
        return ciphertext


def reset_fernet():
    """Reset cached fernet instance (for testing)."""
    global _fernet_instance
    _fernet_instance = None
