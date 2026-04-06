"""Admin blueprint: user management, roles, permissions, sessions, audit log."""
from flask import (
    Blueprint, request, render_template, redirect, url_for, flash, g,
)

from backend.extensions import db
from backend.middleware.auth_middleware import login_required
from backend.middleware.rbac_middleware import requires_permission
from backend.middleware.tenant_middleware import tenant_query
from backend.models.tenancy import User, UserRole, UserSession, Department
from backend.models.system import (
    Role, Permission, RolePermission, AuditLog,
)
from backend.models.base import utcnow, generate_uuid
from backend.services.auth_service import hash_password, admin_reset_password
from backend.services.session_service import get_user_sessions, revoke_session
from backend.services.permission_service import simulate_permission
from backend.services.audit_service import log_action, get_audit_log
from backend.utils.htmx import (
    is_htmx_request, htmx_redirect, validation_error_response, forbidden_response,
)
from backend.utils.validators import validate_password
from backend.logging import get_logger

logger = get_logger('admin_bp')
admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


def _load_user_resource(user_id, **kwargs):
    """ABAC resource loader: verify user belongs to current tenant."""
    user = tenant_query(User).filter_by(id=user_id).first()
    return {'tenant_id': user.tenant_id, 'department_id': user.department_id} if user else None


def _load_role_resource(role_id, **kwargs):
    """ABAC resource loader: verify role belongs to current tenant."""
    role = tenant_query(Role).filter_by(id=role_id).first()
    return {'tenant_id': role.tenant_id} if role else None


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

@admin_bp.route('/users')
@login_required
@requires_permission('admin.users.view')
def users_list():
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', None)
    logger.info(f'[admin][users_list] page={page} search={search}')

    query = tenant_query(User).order_by(User.display_name)
    if search:
        query = query.filter(
            db.or_(
                User.username.ilike(f'%{search}%'),
                User.display_name.ilike(f'%{search}%'),
                User.email.ilike(f'%{search}%'),
            )
        )

    pagination = query.paginate(page=page, per_page=25, error_out=False)
    logger.info(f'[admin][render] users.html — count={len(pagination.items)} total={pagination.total}')
    return render_template(
        'admin/users.html',
        users=pagination.items,
        pagination=pagination,
        search=search,
    )


@admin_bp.route('/users/create', methods=['GET', 'POST'])
@login_required
@requires_permission('admin.users.create')
def user_create():
    if request.method == 'GET':
        all_roles = tenant_query(Role).order_by(Role.name).all()
        departments = tenant_query(Department).order_by(Department.name).all()
        logger.info(f'[admin][user_create] mode=GET roles_available={len(all_roles)}')
        return render_template('admin/user_form.html', all_roles=all_roles, departments=departments, user=None)

    username = request.form.get('username', '').strip()
    display_name = request.form.get('display_name', '').strip()
    email = request.form.get('email', '').strip()
    password = request.form.get('password', '').strip()
    department_id = request.form.get('department_id', '').strip() or None
    role_ids = request.form.getlist('role_ids')
    logger.info(f'[admin][user_create] mode=POST username={username} roles={len(role_ids)}')

    errors = []
    if not username:
        errors.append('Username is required.')
    if not display_name:
        errors.append('Display name is required.')
    if not password:
        errors.append('Password is required.')
    else:
        pw_errors = validate_password(password)
        errors.extend(pw_errors)

    # Check uniqueness within tenant
    if username and tenant_query(User).filter_by(username=username).first():
        errors.append('Username already exists in this organization.')

    if errors:
        return validation_error_response(errors)

    user = User(
        tenant_id=g.tenant_id,
        username=username,
        display_name=display_name,
        email=email or None,
        password_hash=hash_password(password),
        department_id=department_id,
        force_password_change=True,
    )
    db.session.add(user)
    db.session.flush()

    # Assign roles
    for role_id in role_ids:
        role = tenant_query(Role).filter_by(id=role_id).first()
        if role:
            ur = UserRole(user_id=user.id, role_id=role.id)
            db.session.add(ur)

    log_action(
        g.tenant_id, g.current_user.id, 'admin.user_created',
        'user', user.id, f'Created user: {username}',
    )
    db.session.commit()

    logger.info(f'[admin][user_create] created user_id={user.id} username={username}')
    flash(f'User "{username}" created.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('admin.user_detail', user_id=user.id))
    return redirect(url_for('admin.user_detail', user_id=user.id))


@admin_bp.route('/users/<user_id>')
@login_required
@requires_permission('admin.users.view')
def user_detail(user_id):
    logger.info(f'[admin][user_detail] user_id={user_id}')
    user = tenant_query(User).filter_by(id=user_id).first()
    if not user:
        logger.warning(f'[admin][user_detail] user not found: {user_id}')
        flash('User not found.', 'error')
        return redirect(url_for('admin.users_list'))

    sessions = get_user_sessions(user_id)
    logger.info(f'[admin][render] user_detail.html — user_id={user_id} sessions={len(sessions)}')
    return render_template('admin/user_detail.html', user=user, sessions=sessions)


@admin_bp.route('/users/<user_id>/update', methods=['POST'])
@login_required
@requires_permission('admin.users.update', resource_loader=_load_user_resource)
def user_update(user_id):
    logger.info(f'[admin][user_update] user_id={user_id}')
    user = tenant_query(User).filter_by(id=user_id).first()
    if not user:
        logger.warning(f'[admin][user_update] user not found: {user_id}')
        return validation_error_response(['User not found.'])

    display_name = request.form.get('display_name', '').strip()
    email = request.form.get('email', '').strip()
    is_active = request.form.get('is_active') == 'on'
    role_ids = request.form.getlist('role_ids')

    if display_name:
        user.display_name = display_name
    user.email = email or None
    user.is_active = is_active
    user.updated_at = utcnow()

    # Sync roles
    UserRole.query.filter_by(user_id=user.id).delete()
    for role_id in role_ids:
        role = tenant_query(Role).filter_by(id=role_id).first()
        if role:
            ur = UserRole(user_id=user.id, role_id=role.id)
            db.session.add(ur)

    log_action(
        g.tenant_id, g.current_user.id, 'admin.user_updated',
        'user', user.id, f'Updated user: {user.username}',
    )
    db.session.commit()

    logger.info(f'[admin][user_update] user_id={user_id} updated successfully')
    flash('User updated.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('admin.user_detail', user_id=user.id))
    return redirect(url_for('admin.user_detail', user_id=user.id))


@admin_bp.route('/users/<user_id>/reset-password', methods=['POST'])
@login_required
@requires_permission('admin.users.reset_password', resource_loader=_load_user_resource)
def user_reset_password(user_id):
    logger.info(f'[admin][reset_password] user_id={user_id}')
    user = tenant_query(User).filter_by(id=user_id).first()
    if not user:
        logger.warning(f'[admin][reset_password] user not found: {user_id}')
        return validation_error_response(['User not found.'])

    new_password = request.form.get('new_password', '').strip()
    if not new_password:
        return validation_error_response(['Password is required.'])
    pw_errors = validate_password(new_password)
    if pw_errors:
        return validation_error_response(pw_errors)

    success, errors = admin_reset_password(g.current_user, user, new_password)
    if not success:
        logger.error(f'[admin][reset_password] failed for user_id={user_id}')
        return validation_error_response(errors)

    logger.info(f'[admin][reset_password] success for user_id={user_id} username={user.username}')
    flash(f'Password reset for {user.username}. They will be required to change it on next login.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('admin.user_detail', user_id=user.id))
    return redirect(url_for('admin.user_detail', user_id=user.id))


@admin_bp.route('/users/<user_id>/unlock', methods=['POST'])
@login_required
@requires_permission('admin.users.update', resource_loader=_load_user_resource)
def user_unlock(user_id):
    logger.info(f'[admin][unlock] user_id={user_id}')
    user = tenant_query(User).filter_by(id=user_id).first()
    if not user:
        logger.warning(f'[admin][unlock] user not found: {user_id}')
        return validation_error_response(['User not found.'])

    user.is_locked = False
    user.failed_attempts = 0
    user.locked_until = None
    user.updated_at = utcnow()

    log_action(
        g.tenant_id, g.current_user.id, 'admin.user_unlocked',
        'user', user.id, f'Unlocked account: {user.username}',
    )
    db.session.commit()

    logger.info(f'[admin][unlock] unlocked user_id={user_id} username={user.username}')
    flash(f'Account for {user.username} has been unlocked.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('admin.user_detail', user_id=user.id))
    return redirect(url_for('admin.user_detail', user_id=user.id))


@admin_bp.route('/users/<user_id>', methods=['DELETE'])
@login_required
@requires_permission('admin.users.update', resource_loader=_load_user_resource)
def user_delete(user_id):
    """Admin-led user deletion (soft-delete)."""
    logger.info(f'[admin][user_delete] user_id={user_id}')
    user = tenant_query(User).filter_by(id=user_id).first_or_404()

    if user.id == g.current_user.id:
        return validation_error_response(['Cannot delete your own account.'])

    from backend.services.session_service import revoke_all_sessions
    revoke_all_sessions(user.id)
    user.is_active = False
    user.is_deleted = True
    user.updated_at = utcnow()

    log_action(g.tenant_id, g.current_user.id, 'admin.user_deleted',
               'user', user.id, f'Deleted user: {user.username}')
    db.session.commit()

    logger.info(f'[admin][user_delete] deleted user={user.username}')
    flash(f'User {user.username} has been deleted.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('admin.users_list'))
    return redirect(url_for('admin.users_list'))


# ---------------------------------------------------------------------------
# Sessions
# ---------------------------------------------------------------------------

@admin_bp.route('/users/<user_id>/sessions')
@login_required
@requires_permission('admin.sessions.manage')
def user_sessions(user_id):
    logger.info(f'[admin][user_sessions] user_id={user_id}')
    user = tenant_query(User).filter_by(id=user_id).first()
    if not user:
        logger.warning(f'[admin][user_sessions] user not found: {user_id}')
        flash('User not found.', 'error')
        return redirect(url_for('admin.users_list'))

    sessions = get_user_sessions(user_id)
    logger.info(f'[admin][render] sessions.html — user_id={user_id} sessions={len(sessions)}')
    return render_template('admin/sessions.html', user=user, sessions=sessions)


@admin_bp.route('/sessions/<session_id>/revoke', methods=['POST'])
@login_required
@requires_permission('admin.sessions.manage')
def session_revoke(session_id):
    logger.info(f'[admin][session_revoke] session_id={session_id}')

    # Single tenant-scoped query: join Session→User, filter by tenant_id.
    # Returns generic 404 regardless of whether session exists in another tenant.
    session = (
        db.session.query(UserSession)
        .join(User, UserSession.user_id == User.id)
        .filter(
            UserSession.id == session_id,
            UserSession.is_active == True,
            User.tenant_id == g.tenant_id,
            User.is_deleted == False,
        )
        .first()
    )
    # Indistinguishable response: same message + redirect for all outcomes
    # (not found, wrong tenant, already revoked, or success)
    if session:
        user = db.session.get(User, session.user_id)
        revoke_session(session_id, session.user_id)
        log_action(g.tenant_id, g.current_user.id, 'admin.session_revoked',
                   'user_session', session_id,
                   f'Revoked session for user: {user.username}')
        logger.info(f'[admin][session_revoke] revoked session_id={session_id}')
    else:
        logger.info(f'[admin][session_revoke] session_id={session_id} not found or not in tenant')

    flash('Session processed.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('admin.users_list'))
    return redirect(url_for('admin.users_list'))


# ---------------------------------------------------------------------------
# Roles
# ---------------------------------------------------------------------------

@admin_bp.route('/roles')
@login_required
@requires_permission('admin.roles.view')
def roles_list():
    logger.info('[admin][roles_list] loading roles')
    roles = tenant_query(Role).order_by(Role.name).all()
    logger.info(f'[admin][render] roles.html — roles={len(roles)}')
    return render_template('admin/roles.html', roles=roles)


@admin_bp.route('/roles/create', methods=['GET', 'POST'])
@login_required
@requires_permission('admin.roles.manage')
def role_create():
    if request.method == 'GET':
        permissions = Permission.query.filter_by(is_deleted=False).order_by(
            Permission.category, Permission.codename
        ).all()
        logger.info(f'[admin][role_create] mode=GET permissions_available={len(permissions)}')
        return render_template('admin/role_form.html', role=None, permissions=permissions)

    name = request.form.get('name', '').strip()
    description = request.form.get('description', '').strip()
    permission_ids = request.form.getlist('permission_ids')
    logger.info(f'[admin][role_create] mode=POST name={name} permissions={len(permission_ids)}')

    errors = []
    if not name:
        errors.append('Role name is required.')
    if tenant_query(Role).filter_by(name=name).first():
        errors.append(f'Role "{name}" already exists.')
    if errors:
        return validation_error_response(errors)

    role = Role(
        tenant_id=g.tenant_id,
        name=name,
        description=description or None,
    )
    db.session.add(role)
    db.session.flush()

    for pid in permission_ids:
        rp = RolePermission(role_id=role.id, permission_id=pid)
        db.session.add(rp)

    log_action(
        g.tenant_id, g.current_user.id, 'admin.role_created',
        'role', role.id, f'Created role: {name}',
    )
    db.session.commit()

    logger.info(f'[admin][role_create] created role_id={role.id} name={name}')
    flash(f'Role "{name}" created.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('admin.role_detail', role_id=role.id))
    return redirect(url_for('admin.role_detail', role_id=role.id))


@admin_bp.route('/roles/<role_id>')
@login_required
@requires_permission('admin.roles.view')
def role_detail(role_id):
    logger.info(f'[admin][role_detail] role_id={role_id}')
    role = tenant_query(Role).filter_by(id=role_id).first()
    if not role:
        logger.warning(f'[admin][role_detail] role not found: {role_id}')
        flash('Role not found.', 'error')
        return redirect(url_for('admin.roles_list'))

    all_permissions = Permission.query.filter_by(is_deleted=False).order_by(
        Permission.category, Permission.codename
    ).all()
    assigned_ids = {p.id for p in role.permissions}

    logger.info(f'[admin][render] role_detail.html — role_id={role_id} permissions={len(all_permissions)} assigned={len(assigned_ids)}')
    return render_template(
        'admin/role_detail.html',
        role=role,
        all_permissions=all_permissions,
        assigned_ids=assigned_ids,
    )


@admin_bp.route('/roles/<role_id>/permissions', methods=['POST'])
@login_required
@requires_permission('admin.roles.manage', resource_loader=_load_role_resource)
def role_permissions_update(role_id):
    logger.info(f'[admin][role_permissions_update] role_id={role_id}')
    role = tenant_query(Role).filter_by(id=role_id).first()
    if not role:
        logger.warning(f'[admin][role_permissions_update] role not found: {role_id}')
        return validation_error_response(['Role not found.'])

    if role.is_system:
        return validation_error_response(['Cannot modify system roles.'])

    permission_ids = request.form.getlist('permission_ids')

    # Replace all role permissions
    RolePermission.query.filter_by(role_id=role.id).delete()
    for pid in permission_ids:
        rp = RolePermission(role_id=role.id, permission_id=pid)
        db.session.add(rp)

    log_action(
        g.tenant_id, g.current_user.id, 'admin.role_permissions_updated',
        'role', role.id,
        f'Updated permissions for role: {role.name} ({len(permission_ids)} permissions)',
    )
    db.session.commit()

    logger.info(f'[admin][role_permissions_update] role_id={role_id} permissions={len(permission_ids)} updated')
    flash('Role permissions updated.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('admin.role_detail', role_id=role.id))
    return redirect(url_for('admin.role_detail', role_id=role.id))


# ---------------------------------------------------------------------------
# Permission Simulation
# ---------------------------------------------------------------------------

@admin_bp.route('/permissions/simulate', methods=['GET'])
@login_required
@requires_permission('admin.permissions.simulate')
def permission_simulate_form():
    logger.info('[admin][permission_simulate] loading simulation form')
    users = tenant_query(User).filter_by(is_active=True).order_by(User.display_name).all()
    permissions = Permission.query.filter_by(is_deleted=False).order_by(
        Permission.codename
    ).all()
    logger.info(f'[admin][render] permission_simulation.html — users={len(users)} permissions={len(permissions)}')
    return render_template(
        'admin/permission_simulation.html',
        users=users,
        permissions=permissions,
    )


@admin_bp.route('/permissions/simulate', methods=['POST'])
@login_required
@requires_permission('admin.permissions.simulate')
def permission_simulate_run():
    logger.info('[admin][permission_simulate_run] running simulation')
    user_id = request.form.get('user_id', '').strip()
    codename = request.form.get('codename', '').strip()

    # Gather resource attributes from form
    resource_attrs = {}
    attr_keys = request.form.getlist('attr_key')
    attr_values = request.form.getlist('attr_value')
    for k, v in zip(attr_keys, attr_values):
        if k.strip() and v.strip():
            resource_attrs[k.strip()] = v.strip()

    if not user_id or not codename:
        return validation_error_response(['User and permission codename are required.'])

    # Cross-tenant guard: verify target user belongs to current tenant
    target_user = tenant_query(User).filter_by(id=user_id).first()
    if not target_user:
        logger.warning(f'[admin][permission_simulate_run] cross-tenant attempt or unknown user_id={user_id}')
        return forbidden_response('Cannot simulate permissions for a user outside your organization.')

    logger.info(f'[admin][permission_simulate_run] user_id={user_id} codename={codename} attrs={len(resource_attrs)}')

    result = simulate_permission(
        user_id=user_id,
        codename=codename,
        resource_attrs=resource_attrs or None,
    )

    logger.info(f'[admin][render] _simulation_result.html — codename={codename} result={result}')
    return render_template(
        'admin/_simulation_result.html',
        result=result,
        codename=codename,
    )


# ---------------------------------------------------------------------------
# Roll-Call Reason Management
# ---------------------------------------------------------------------------

@admin_bp.route('/rollcall-reasons')
@login_required
@requires_permission('admin.roles.manage')
def rollcall_reasons():
    """List and manage configurable roll-call absence reasons."""
    from backend.models.inspection import RollCallReason
    reasons = tenant_query(RollCallReason).order_by(RollCallReason.sort_order).all()
    logger.info(f'[admin][rollcall_reasons] count={len(reasons)}')
    return render_template('admin/rollcall_reasons.html', reasons=reasons)


@admin_bp.route('/rollcall-reasons', methods=['POST'])
@login_required
@requires_permission('admin.roles.manage')
def rollcall_reason_create():
    """Create a new roll-call absence reason."""
    from backend.models.inspection import RollCallReason
    code = request.form.get('code', '').strip().lower()
    label = request.form.get('label', '').strip()
    if not code or not label:
        return validation_error_response(['Code and label are required.'])

    existing = tenant_query(RollCallReason).filter_by(code=code).first()
    if existing:
        return validation_error_response([f'Reason code "{code}" already exists.'])

    reason = RollCallReason(
        tenant_id=g.tenant_id, code=code, label=label,
        sort_order=int(request.form.get('sort_order', 0)),
    )
    db.session.add(reason)
    db.session.commit()
    logger.info(f'[admin][rollcall_reason_create] code={code} label={label}')
    flash(f'Reason "{label}" created.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('admin.rollcall_reasons'))
    return redirect(url_for('admin.rollcall_reasons'))


# ---------------------------------------------------------------------------
# Audit Log
# ---------------------------------------------------------------------------

@admin_bp.route('/audit')
@login_required
@requires_permission('admin.audit.view')
def audit_log():
    page = request.args.get('page', 1, type=int)
    resource_type = request.args.get('resource_type', None)
    user_id_filter = request.args.get('user_id', None)
    per_page = 50
    logger.info(f'[admin][audit_log] page={page} resource_type={resource_type} user_id={user_id_filter}')

    query = tenant_query(AuditLog).order_by(AuditLog.created_at.desc())
    if resource_type:
        query = query.filter(AuditLog.resource_type == resource_type)
    if user_id_filter:
        query = query.filter(AuditLog.user_id == user_id_filter)

    pagination = query.paginate(page=page, per_page=per_page, error_out=False)

    users = tenant_query(User).order_by(User.display_name).all()
    logger.info(f'[admin][render] audit_log.html — count={len(pagination.items)} total={pagination.total}')
    return render_template(
        'admin/audit_log.html',
        entries=pagination.items,
        pagination=pagination,
        users=users,
        resource_type=resource_type,
        user_id_filter=user_id_filter,
    )
