"""Session management: validation, multi-device tracking, revocation."""
from flask import current_app

from backend.extensions import db
from backend.models.tenancy import User, UserSession
from backend.models.base import utcnow
from backend.logging import get_logger

logger = get_logger('session')


def validate_session(token):
    """Validate a session token. Returns (user, session) or (None, None)."""
    session = UserSession.query.filter_by(token=token, is_active=True).first()
    if not session:
        return None, None

    now = utcnow()

    # Check absolute timeout
    if now > session.expires_at:
        session.is_active = False
        db.session.commit()
        logger.info(f'[session][expired] Absolute timeout for user_id: {session.user_id}')
        return None, None

    # Check idle timeout
    idle_timeout = current_app.config['SESSION_IDLE_TIMEOUT']
    idle_delta = (now - session.last_activity).total_seconds()
    if idle_delta > idle_timeout:
        session.is_active = False
        db.session.commit()
        logger.info(f'[session][expired] Idle timeout for user_id: {session.user_id}')
        return None, None

    # Don't allow navigation if 2FA is pending (only allow 2FA endpoints)
    if session.pending_2fa:
        user = User.query.get(session.user_id)
        return user, session

    # Update last activity
    session.last_activity = now
    db.session.commit()

    user = User.query.filter_by(id=session.user_id, is_deleted=False, is_active=True).first()
    if not user:
        session.is_active = False
        db.session.commit()
        return None, None

    return user, session


def get_user_sessions(user_id):
    """Get all active sessions for a user."""
    return UserSession.query.filter_by(
        user_id=user_id, is_active=True
    ).order_by(UserSession.last_activity.desc()).all()


def revoke_session(session_id, user_id):
    """Revoke a specific session."""
    session = UserSession.query.filter_by(
        id=session_id, user_id=user_id, is_active=True
    ).first()
    if session:
        session.is_active = False
        db.session.commit()
        logger.info(f'[session][revoke] Session {session_id} revoked for user_id: {user_id}')
        return True
    return False


def revoke_all_sessions(user_id, except_token=None):
    """Revoke all sessions for a user, optionally keeping one."""
    sessions = UserSession.query.filter_by(user_id=user_id, is_active=True)
    if except_token:
        sessions = sessions.filter(UserSession.token != except_token)

    count = 0
    for session in sessions.all():
        session.is_active = False
        count += 1

    db.session.commit()
    logger.info(f'[session][revoke_all] Revoked {count} sessions for user_id: {user_id}')
    return count
