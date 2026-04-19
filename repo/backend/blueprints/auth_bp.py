"""Auth blueprint: login, logout, TOTP, password management, account deletion."""
import io
import base64
from flask import Blueprint, request, render_template, redirect, url_for, flash, g, make_response

from backend.extensions import db

from backend.services.auth_service import (
    authenticate, verify_totp, setup_totp, enable_totp,
    change_password as do_change_password, logout as do_logout
)
from backend.middleware.auth_middleware import login_required
from backend.utils.htmx import is_htmx_request, validation_error_response, htmx_redirect
from backend.logging import get_logger

logger = get_logger('auth_bp')
auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        if g.get('current_user'):
            return redirect(url_for('dashboard.index'))
        logger.info('[auth][render] login.html — unauthenticated user')
        # Pass through errors if present in query args (for redirect with error)
        errors = request.args.getlist('error')
        return render_template('auth/login.html', errors=errors if errors else None)

    org_code = request.form.get('org_code', '').strip()
    username = request.form.get('username', '').strip()
    password = request.form.get('password', '')
    logger.info(f'[auth][login] attempt for org={org_code} username={username}')

    if not org_code or not username or not password:
        error_list = ['Organization code, username, and password are required.']
        if is_htmx_request():
            return validation_error_response(error_list)
        return render_template('auth/login.html', errors=error_list), 422

    user, session, error = authenticate(
        username, password,
        org_slug=org_code,
        ip_address=request.remote_addr,
        device_info=request.headers.get('User-Agent', '')[:500]
    )

    if error:
        logger.warning(f'[auth][login] failed for username={username}: {error}')
        if is_htmx_request():
            return validation_error_response([error])
        return render_template('auth/login.html', errors=[error]), 422

    logger.info(f'[auth][login] success user_id={user.id} username={username} pending_2fa={session.pending_2fa}')

    if session.pending_2fa:
        target = url_for('auth.totp_verify')
    else:
        target = url_for('dashboard.index')

    if is_htmx_request():
        resp = make_response('', 200)
        resp.headers['HX-Redirect'] = target
    else:
        resp = make_response(redirect(target))

    resp.set_cookie('session_token', session.token, httponly=True, samesite='Lax',
                     max_age=43200)
    return resp


@auth_bp.route('/logout', methods=['POST', 'GET'])
def logout():
    logger.info(f'[auth][logout] user={g.get("current_user").username if g.get("current_user") else "unknown"}')
    token = request.cookies.get('session_token')
    if token:
        do_logout(token)

    resp = make_response(redirect(url_for('auth.login')))
    resp.delete_cookie('session_token')
    return resp


@auth_bp.route('/totp-verify', methods=['GET', 'POST'])
def totp_verify():
    logger.info('[auth][totp_verify] verifying TOTP')
    if not g.get('current_user') or not g.get('user_session'):
        return redirect(url_for('auth.login'))

    if request.method == 'GET':
        logger.info(f'[auth][render] totp_verify.html — user={g.current_user.username}')
        return render_template('auth/totp_verify.html')

    code = request.form.get('code', '').strip()
    if not code:
        return validation_error_response(['Please enter a verification code.'])

    success, error = verify_totp(g.current_user, code, g.user_session)
    if not success:
        logger.warning(f'[auth][totp_verify] failed for user={g.current_user.username}: {error}')
        return validation_error_response([error])

    logger.info(f'[auth][totp_verify] success for user={g.current_user.username}')
    if is_htmx_request():
        return htmx_redirect(url_for('dashboard.index'))
    return redirect(url_for('dashboard.index'))


@auth_bp.route('/totp-setup', methods=['GET'])
@login_required
def totp_setup():
    logger.info(f'[auth][totp_setup] user={g.current_user.username}')
    secret, uri = setup_totp(g.current_user)

    # Generate QR code as base64 PNG
    import qrcode
    qr = qrcode.make(uri)
    buf = io.BytesIO()
    qr.save(buf, format='PNG')
    qr_b64 = base64.b64encode(buf.getvalue()).decode('utf-8')

    logger.info(f'[auth][render] totp_setup.html — user={g.current_user.username}')
    return render_template('auth/totp_setup.html', qr_code_b64=qr_b64, secret=secret)


@auth_bp.route('/totp-enable', methods=['POST'])
@login_required
def totp_enable():
    logger.info(f'[auth][totp_enable] user={g.current_user.username}')
    code = request.form.get('code', '').strip()
    if not code:
        return validation_error_response(['Please enter a verification code.'])

    success, error = enable_totp(g.current_user, code)
    if not success:
        logger.warning(f'[auth][totp_enable] failed for user={g.current_user.username}: {error}')
        return validation_error_response([error])

    logger.info(f'[auth][totp_enable] success for user={g.current_user.username}')
    flash('Two-factor authentication has been enabled.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('dashboard.index'))
    return redirect(url_for('dashboard.index'))


@auth_bp.route('/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'GET':
        logger.info(f'[auth][render] change_password.html — user={g.current_user.username}')
        return render_template('auth/change_password.html')

    logger.info(f'[auth][change_password] user={g.current_user.username}')
    old_password = request.form.get('old_password', '')
    new_password = request.form.get('new_password', '')
    confirm_password = request.form.get('confirm_password', '')

    if new_password != confirm_password:
        return validation_error_response(['Passwords do not match.'])

    success, errors = do_change_password(g.current_user, old_password, new_password)
    if not success:
        logger.warning(f'[auth][change_password] failed for user={g.current_user.username}')
        return validation_error_response(errors)

    logger.info(f'[auth][change_password] success for user={g.current_user.username}')
    flash('Password changed successfully.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('dashboard.index'))
    return redirect(url_for('dashboard.index'))


@auth_bp.route('/delete-account', methods=['POST'])
@login_required
def delete_account():
    """Self-service account deletion. Soft-deletes user and revokes all sessions."""
    from backend.services.session_service import revoke_all_sessions
    from backend.services.audit_service import log_action

    user = g.current_user
    logger.info(f'[auth][delete_account] user={user.username} id={user.id}')

    log_action(user.tenant_id, user.id, 'auth.account_deleted',
               'user', user.id, f'Self-deletion by {user.username}')

    revoke_all_sessions(user.id)
    user.is_active = False
    user.is_deleted = True
    db.session.commit()

    resp = make_response(redirect(url_for('auth.login')))
    resp.delete_cookie('session_token')
    flash('Your account has been deleted.', 'info')
    logger.info(f'[auth][delete_account] completed for user={user.username}')
    return resp
