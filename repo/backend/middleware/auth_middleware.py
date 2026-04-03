"""Authentication middleware — decorators for route protection."""
from functools import wraps
from flask import g, redirect, url_for, request

from backend.utils.htmx import is_htmx_request, forbidden_response


def login_required(f):
    """Require an authenticated, non-pending-2FA session."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if not g.get('current_user'):
            if is_htmx_request():
                return forbidden_response('Please log in to continue.')
            return redirect(url_for('auth.login'))

        session = g.get('user_session')
        if session and session.pending_2fa:
            if is_htmx_request():
                return forbidden_response('Please complete 2FA verification.')
            return redirect(url_for('auth.totp_verify'))

        if g.current_user.force_password_change:
            if request.endpoint != 'auth.change_password':
                return redirect(url_for('auth.change_password'))

        return f(*args, **kwargs)
    return decorated


def guest_only(f):
    """Only allow unauthenticated users (login/register pages)."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if g.get('current_user') and not g.get('user_session', None) or \
           (g.get('user_session') and not g.user_session.pending_2fa):
            if g.get('current_user'):
                return redirect(url_for('dashboard.index'))
        return f(*args, **kwargs)
    return decorated
