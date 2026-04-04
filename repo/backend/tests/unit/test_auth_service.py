"""Unit tests for auth service."""
import pytest
from backend.services.auth_service import (
    hash_password, verify_password, authenticate, change_password,
    setup_totp, enable_totp
)
from backend.models.tenancy import User
from backend.extensions import db


class TestPasswordHashing:
    def test_hash_and_verify(self, app):
        with app.app_context():
            hashed = hash_password('TestPassword1!')
            assert verify_password('TestPassword1!', hashed)
            assert not verify_password('WrongPassword1!', hashed)

    def test_different_hashes(self, app):
        with app.app_context():
            h1 = hash_password('TestPassword1!')
            h2 = hash_password('TestPassword1!')
            assert h1 != h2  # Different salts


class TestAuthentication:
    ORG = 'test-org'

    def test_successful_login(self, app, admin_user):
        user, session, error = authenticate('testadmin', 'Admin@12345678', org_slug=self.ORG)
        assert user is not None
        assert session is not None
        assert error is None
        assert session.pending_2fa is False

    def test_wrong_password(self, app, admin_user):
        user, session, error = authenticate('testadmin', 'WrongPassword!', org_slug=self.ORG)
        assert user is None
        assert session is None
        assert error == 'Invalid username or password.'

    def test_nonexistent_user(self, app, tenant):
        user, session, error = authenticate('nonexistent', 'whatever', org_slug=self.ORG)
        assert user is None
        assert error == 'Invalid username or password.'

    def test_nonexistent_org(self, app):
        user, session, error = authenticate('anyone', 'whatever', org_slug='no-such-org')
        assert user is None
        assert 'Organization not found' in error

    def test_missing_org_slug(self, app):
        user, session, error = authenticate('testadmin', 'Admin@12345678')
        assert user is None
        assert 'Organization code is required' in error

    def test_account_lockout(self, app, admin_user):
        for i in range(5):
            authenticate('testadmin', 'wrong', org_slug=self.ORG)

        user, session, error = authenticate('testadmin', 'Admin@12345678', org_slug=self.ORG)
        assert user is None
        assert error is not None
        assert 'locked' in error.lower()

    def test_inactive_user(self, app, admin_user):
        admin_user.is_active = False
        db.session.commit()
        user, session, error = authenticate('testadmin', 'Admin@12345678', org_slug=self.ORG)
        assert user is None
        assert 'inactive' in error.lower()


class TestPasswordChange:
    def test_successful_change(self, app, admin_user):
        with app.app_context():
            success, errors = change_password(
                admin_user, 'Admin@12345678', 'NewPassword@123'
            )
            assert success is True
            assert errors is None

    def test_wrong_current_password(self, app, admin_user):
        with app.app_context():
            success, errors = change_password(
                admin_user, 'WrongPassword', 'NewPassword@123'
            )
            assert success is False

    def test_weak_new_password(self, app, admin_user):
        with app.app_context():
            success, errors = change_password(
                admin_user, 'Admin@12345678', 'short'
            )
            assert success is False
            assert len(errors) > 0


class TestTOTP:
    def test_setup_totp(self, app, admin_user):
        with app.app_context():
            secret, uri = setup_totp(admin_user)
            assert secret is not None
            assert 'otpauth://' in uri
            assert admin_user.totp_secret_encrypted is not None

    def test_enable_totp_wrong_code(self, app, admin_user):
        with app.app_context():
            setup_totp(admin_user)
            success, error = enable_totp(admin_user, '000000')
            assert success is False

    def test_enable_totp_correct_code(self, app, admin_user):
        with app.app_context():
            import pyotp
            secret, uri = setup_totp(admin_user)
            totp = pyotp.TOTP(secret)
            code = totp.now()
            success, error = enable_totp(admin_user, code)
            assert success is True
            assert admin_user.totp_enabled is True
