"""Authentication service: login, password hashing, lockout, TOTP."""
import secrets
from datetime import timedelta

import bcrypt
import pyotp
from flask import current_app

from backend.extensions import db
from backend.models.tenancy import User, UserSession
from backend.services.encryption_service import encrypt, decrypt
from backend.services.audit_service import log_action
from backend.models.base import utcnow
from backend.logging import get_logger
from backend.utils.validators import validate_password

logger = get_logger('auth')


def hash_password(password):
    rounds = current_app.config['BCRYPT_ROUNDS']
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt(rounds)).decode('utf-8')


def verify_password(password, password_hash):
    return bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))


def authenticate(username, password, org_slug=None, ip_address=None, device_info=None):
    """Attempt login. Returns (user, session, error_message).

    Handles lockout checking and failed attempt tracking.
    org_slug is required for unambiguous multi-tenant identity resolution.
    """
    from backend.models.tenancy import Organization

    if not org_slug:
        logger.warning(f'[auth][login] Missing org_slug for username={username}')
        return None, None, 'Organization code is required.'

    org = Organization.query.filter_by(slug=org_slug, is_deleted=False).first()
    if not org:
        logger.info(f'[auth][login] Unknown organization: {org_slug}')
        return None, None, 'Organization not found. Check the code and try again.'

    user = User.query.filter_by(
        username=username, tenant_id=org.id, is_deleted=False
    ).first()

    if not user:
        logger.info(f'[auth][login] Failed login attempt for unknown user: {username}@{org_slug}')
        return None, None, 'Invalid username or password.'

    if not user.is_active:
        logger.info(f'[auth][login] Login attempt for inactive user: {username}')
        return None, None, 'Account is inactive. Contact an administrator.'

    # Check lockout
    if user.is_locked and user.locked_until:
        if utcnow() < user.locked_until:
            remaining = (user.locked_until - utcnow()).seconds // 60
            logger.info(f'[auth][login] Locked account login attempt: {username}')
            return None, None, f'Account is locked. Try again in {remaining} minutes.'
        else:
            # Lockout expired, reset
            user.is_locked = False
            user.failed_attempts = 0
            user.locked_until = None
            db.session.commit()

    if not verify_password(password, user.password_hash):
        user.failed_attempts += 1
        user.last_failed_at = utcnow()
        max_attempts = current_app.config['LOCKOUT_ATTEMPTS']

        if user.failed_attempts >= max_attempts:
            lockout_seconds = current_app.config['LOCKOUT_DURATION']
            user.is_locked = True
            user.locked_until = utcnow() + timedelta(seconds=lockout_seconds)
            logger.info(f'[auth][lockout] Account locked: {username} after {max_attempts} attempts')
            log_action(user.tenant_id, user.id, 'account.locked',
                       'user', user.id, f'Locked after {max_attempts} failed attempts',
                       ip_address)

        db.session.commit()
        logger.info(f'[auth][login] Failed password for user: {username} '
                     f'(attempt {user.failed_attempts})')
        return None, None, 'Invalid username or password.'

    # Successful password verification
    user.failed_attempts = 0
    user.last_failed_at = None

    if user.totp_enabled:
        # Create a pending 2FA session
        session = _create_session(user, ip_address, device_info, pending_2fa=True)
        db.session.commit()
        logger.info(f'[auth][login] Password verified, awaiting 2FA: {username}')
        return user, session, None

    session = _create_session(user, ip_address, device_info)
    db.session.commit()
    log_action(user.tenant_id, user.id, 'auth.login', 'user', user.id,
               'Login successful', ip_address)
    logger.info(f'[auth][login] Login successful: {username}')
    return user, session, None


def verify_totp(user, code, session):
    """Verify TOTP code for 2FA. Returns (success, error_message)."""
    if not user.totp_secret_encrypted:
        return False, 'TOTP is not configured.'

    secret = decrypt(user.totp_secret_encrypted)
    totp = pyotp.TOTP(secret)

    if totp.verify(code, valid_window=1):
        session.pending_2fa = False
        db.session.commit()
        log_action(user.tenant_id, user.id, 'auth.2fa_verified', 'user', user.id,
                   '2FA verification successful')
        logger.info(f'[auth][2fa] TOTP verified for user: {user.username}')
        return True, None

    logger.info(f'[auth][2fa] Invalid TOTP code for user: {user.username}')
    return False, 'Invalid verification code.'


def setup_totp(user):
    """Generate a new TOTP secret for the user. Returns (secret, provisioning_uri)."""
    secret = pyotp.random_base32()
    user.totp_secret_encrypted = encrypt(secret)
    db.session.commit()

    totp = pyotp.TOTP(secret)
    uri = totp.provisioning_uri(name=user.username, issuer_name='DormSafe')
    logger.info(f'[auth][2fa] TOTP setup initiated for user: {user.username}')
    return secret, uri


def enable_totp(user, code):
    """Enable TOTP after verifying the first code. Returns (success, error)."""
    secret = decrypt(user.totp_secret_encrypted)
    totp = pyotp.TOTP(secret)

    if totp.verify(code, valid_window=1):
        user.totp_enabled = True
        db.session.commit()
        log_action(user.tenant_id, user.id, 'auth.2fa_enabled', 'user', user.id,
                   '2FA enabled')
        logger.info(f'[auth][2fa] TOTP enabled for user: {user.username}')
        return True, None

    return False, 'Invalid verification code. TOTP not enabled.'


def change_password(user, old_password, new_password):
    """Change user password. Returns (success, errors)."""
    if not verify_password(old_password, user.password_hash):
        return False, ['Current password is incorrect.']

    errors = validate_password(new_password)
    if errors:
        return False, errors

    user.password_hash = hash_password(new_password)
    user.force_password_change = False
    db.session.commit()
    log_action(user.tenant_id, user.id, 'auth.password_changed', 'user', user.id,
               'Password changed')
    logger.info(f'[auth][password] Password changed for user: {user.username}')
    return True, None


def admin_reset_password(admin_user, target_user, new_password):
    """Admin resets a user's password. Forces password change on next login."""
    errors = validate_password(new_password)
    if errors:
        return False, errors

    target_user.password_hash = hash_password(new_password)
    target_user.force_password_change = True
    target_user.is_locked = False
    target_user.failed_attempts = 0
    target_user.locked_until = None
    db.session.commit()

    log_action(admin_user.tenant_id, admin_user.id, 'admin.password_reset',
               'user', target_user.id,
               f'Password reset by admin {admin_user.username}')
    logger.info(f'[auth][admin] Password reset for {target_user.username} '
                 f'by {admin_user.username}')
    return True, None


def logout(session_token):
    """Invalidate a session."""
    session = UserSession.query.filter_by(token=session_token, is_active=True).first()
    if session:
        session.is_active = False
        db.session.commit()
        logger.info(f'[auth][logout] Session invalidated for user_id: {session.user_id}')


def _create_session(user, ip_address=None, device_info=None, pending_2fa=False):
    absolute_timeout = current_app.config['SESSION_ABSOLUTE_TIMEOUT']
    session = UserSession(
        user_id=user.id,
        token=secrets.token_urlsafe(48),
        device_info=device_info,
        ip_address=ip_address,
        expires_at=utcnow() + timedelta(seconds=absolute_timeout),
        pending_2fa=pending_2fa,
    )
    db.session.add(session)
    return session
