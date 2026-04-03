"""Unit tests for encryption service."""
import pytest
from backend.services.encryption_service import encrypt, decrypt, reset_fernet


class TestEncryption:
    def setup_method(self):
        reset_fernet()

    def test_encrypt_decrypt_roundtrip(self, app):
        with app.app_context():
            plaintext = 'my-secret-totp-key'
            ciphertext = encrypt(plaintext)
            assert ciphertext != plaintext
            assert decrypt(ciphertext) == plaintext

    def test_encrypt_none(self, app):
        with app.app_context():
            assert encrypt(None) is None
            assert decrypt(None) is None

    def test_different_encryptions(self, app):
        with app.app_context():
            c1 = encrypt('same-text')
            c2 = encrypt('same-text')
            # Fernet uses random IV, so ciphertexts differ
            assert c1 != c2
            assert decrypt(c1) == decrypt(c2)
