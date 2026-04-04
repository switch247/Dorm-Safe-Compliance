"""Platform admin blueprint — tenant management via RBAC permission template.

Access is governed by the 'platform.manage' permission codename assigned through
the standard Role → RolePermission → Permission model. No boolean flag bypass.
All cross-tenant reads are logged through the audit service.
"""
from flask import Blueprint, request, render_template, redirect, url_for, flash, g

from backend.extensions import db
from backend.middleware.auth_middleware import login_required
from backend.middleware.rbac_middleware import requires_permission
from backend.models.tenancy import Organization, User, Department
from backend.models.base import utcnow
from backend.services.audit_service import log_action
from backend.utils.htmx import (
    is_htmx_request, htmx_redirect, validation_error_response,
)
from backend.logging import get_logger

logger = get_logger('platform_bp')
platform_bp = Blueprint('platform', __name__, url_prefix='/platform')


@platform_bp.route('/tenants')
@login_required
@requires_permission('platform.manage')
def tenant_list():
    """List all organizations (tenants). Guarded by platform.manage permission."""
    tenants = Organization.query.filter_by(is_deleted=False).order_by(Organization.name).all()

    log_action(g.tenant_id, g.current_user.id, 'platform.tenant_list_viewed',
               'organization', None, f'Cross-tenant list viewed ({len(tenants)} orgs)')

    logger.info(f'[platform][tenant_list] user={g.current_user.username} count={len(tenants)}')
    return render_template('platform/tenants.html', tenants=tenants)


@platform_bp.route('/tenants/create', methods=['GET', 'POST'])
@login_required
@requires_permission('platform.manage')
def tenant_create():
    """Create a new organization."""
    if request.method == 'GET':
        return render_template('platform/tenant_form.html', tenant=None)

    name = request.form.get('name', '').strip()
    slug = request.form.get('slug', '').strip().lower()

    errors = []
    if not name:
        errors.append('Organization name is required.')
    if not slug:
        errors.append('Organization code (slug) is required.')
    if slug and Organization.query.filter_by(slug=slug, is_deleted=False).first():
        errors.append(f'Organization code "{slug}" already exists.')
    if errors:
        return validation_error_response(errors)

    org = Organization(name=name, slug=slug)
    db.session.add(org)
    db.session.flush()

    log_action(g.tenant_id, g.current_user.id, 'platform.tenant_created',
               'organization', org.id, f'Created tenant: {name} ({slug})')
    db.session.commit()

    logger.info(f'[platform][tenant_create] name={name} slug={slug} id={org.id}')
    flash(f'Organization "{name}" created.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('platform.tenant_list'))
    return redirect(url_for('platform.tenant_list'))


@platform_bp.route('/tenants/<tenant_id>')
@login_required
@requires_permission('platform.manage')
def tenant_detail(tenant_id):
    """View tenant details. Logs cross-tenant data access."""
    tenant = Organization.query.filter_by(id=tenant_id, is_deleted=False).first_or_404()
    users = User.query.filter_by(tenant_id=tenant_id, is_deleted=False).all()
    departments = Department.query.filter_by(tenant_id=tenant_id, is_deleted=False).all()

    log_action(g.tenant_id, g.current_user.id, 'platform.tenant_detail_viewed',
               'organization', tenant_id,
               f'Cross-tenant detail: {tenant.name} (users={len(users)})')

    logger.info(f'[platform][tenant_detail] tenant={tenant.name} users={len(users)}')
    return render_template('platform/tenant_detail.html',
                           tenant=tenant, users=users, departments=departments)


@platform_bp.route('/tenants/<tenant_id>/toggle', methods=['POST'])
@login_required
@requires_permission('platform.manage')
def tenant_toggle(tenant_id):
    """Activate or deactivate a tenant."""
    tenant = Organization.query.filter_by(id=tenant_id, is_deleted=False).first_or_404()
    tenant.is_active = not tenant.is_active
    db.session.commit()

    status = 'activated' if tenant.is_active else 'deactivated'
    log_action(g.tenant_id, g.current_user.id, f'platform.tenant_{status}',
               'organization', tenant.id, f'Tenant {status}: {tenant.name}')

    logger.info(f'[platform][tenant_toggle] tenant={tenant.name} active={tenant.is_active}')
    flash(f'Organization "{tenant.name}" {status}.', 'success')
    if is_htmx_request():
        return htmx_redirect(url_for('platform.tenant_detail', tenant_id=tenant_id))
    return redirect(url_for('platform.tenant_detail', tenant_id=tenant_id))
