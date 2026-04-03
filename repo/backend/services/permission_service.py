"""RBAC + ABAC Permission Evaluation Engine.

RBAC: Role → RolePermission → Permission (codename)
ABAC: AttributeRule restricts scope (tenant, department, ownership)
"""
from dataclasses import dataclass, field
from typing import Optional

from flask import g

from backend.extensions import db
from backend.models.system import Permission, Role, RolePermission, AttributeRule
from backend.models.tenancy import User
from backend.logging import get_logger

logger = get_logger('permission')


@dataclass
class PermissionResult:
    allowed: bool
    reason: str = ''
    traces: list = field(default_factory=list)


def check_permission(user, codename, resource=None):
    """Evaluate whether user has the given permission, with optional ABAC resource check.

    Args:
        user: User model instance
        codename: Permission codename (e.g. 'inspection.record.create')
        resource: Optional dict or model with attributes for ABAC evaluation

    Returns:
        PermissionResult with allowed, reason, and evaluation traces
    """
    if user is None:
        return PermissionResult(allowed=False, reason='No authenticated user')

    traces = []

    # Step 1: Find the permission
    permission = Permission.query.filter_by(codename=codename, is_deleted=False).first()
    if not permission:
        traces.append(f'Permission "{codename}" not found in system')
        return PermissionResult(allowed=False, reason=f'Unknown permission: {codename}',
                                traces=traces)

    # Step 2: Get user's roles
    user_roles = user.roles
    if not user_roles:
        traces.append(f'User "{user.username}" has no roles assigned')
        return PermissionResult(allowed=False, reason='No roles assigned', traces=traces)

    # Step 3: Check if any role grants this permission
    matching_roles = []
    for role in user_roles:
        has_perm = RolePermission.query.filter_by(
            role_id=role.id, permission_id=permission.id
        ).first()
        if has_perm:
            matching_roles.append(role)
            traces.append(f'Role "{role.name}" grants permission "{codename}" ✓')
        else:
            traces.append(f'Role "{role.name}" does NOT grant permission "{codename}" ✗')

    if not matching_roles:
        return PermissionResult(
            allowed=False,
            reason=f'No role grants permission "{codename}"',
            traces=traces
        )

    # Step 4: ABAC — check attribute rules if resource provided
    if resource is not None:
        for role in matching_roles:
            rules = AttributeRule.query.filter_by(
                role_id=role.id, permission_id=permission.id, is_deleted=False
            ).all()

            if not rules:
                traces.append(f'Role "{role.name}": No ABAC rules — access granted')
                return PermissionResult(allowed=True,
                                        reason=f'Granted via role "{role.name}" (no ABAC restrictions)',
                                        traces=traces)

            all_pass = True
            for rule in rules:
                result = _evaluate_rule(rule, user, resource)
                traces.append(f'ABAC rule: {rule.attribute_key} {rule.operator} '
                              f'{rule.attribute_value} → {"PASS" if result else "FAIL"}')
                if not result:
                    all_pass = False

            if all_pass:
                return PermissionResult(
                    allowed=True,
                    reason=f'Granted via role "{role.name}" (all ABAC rules passed)',
                    traces=traces
                )

        return PermissionResult(
            allowed=False,
            reason='ABAC attribute rules not satisfied',
            traces=traces
        )

    # No resource to check — RBAC-only check passes
    return PermissionResult(
        allowed=True,
        reason=f'Granted via role "{matching_roles[0].name}"',
        traces=traces
    )


def simulate_permission(user_id, codename, resource_attrs=None):
    """Run permission check for simulation UI. Returns full trace."""
    user = User.query.get(user_id)
    if not user:
        return PermissionResult(allowed=False, reason='User not found')

    resource = resource_attrs if resource_attrs else None
    return check_permission(user, codename, resource)


def get_user_permissions(user):
    """Get all permission codenames for a user across all roles."""
    if not user:
        return set()

    codenames = set()
    for role in user.roles:
        perms = db.session.query(Permission.codename).join(
            RolePermission, RolePermission.permission_id == Permission.id
        ).filter(
            RolePermission.role_id == role.id,
            Permission.is_deleted == False
        ).all()
        codenames.update(p[0] for p in perms)

    return codenames


def _evaluate_rule(rule, user, resource):
    """Evaluate a single ABAC attribute rule against user and resource."""
    expected = _resolve_value(rule.attribute_value, user)
    actual = _get_resource_attr(resource, rule.attribute_key)

    if rule.operator == 'eq':
        return str(actual) == str(expected)
    elif rule.operator == 'neq':
        return str(actual) != str(expected)
    elif rule.operator == 'in':
        if isinstance(expected, (list, set, tuple)):
            return str(actual) in [str(v) for v in expected]
        return str(actual) in str(expected).split(',')
    elif rule.operator == 'contains':
        return str(expected) in str(actual)
    else:
        logger.warning(f'[permission][abac] Unknown operator: {rule.operator}')
        return False


def _resolve_value(value_expr, user):
    """Resolve $user.* variables in attribute values."""
    if not isinstance(value_expr, str) or not value_expr.startswith('$user.'):
        return value_expr

    attr = value_expr[6:]  # strip '$user.'
    if attr == 'id':
        return user.id
    elif attr == 'tenant_id':
        return user.tenant_id
    elif attr == 'department_id':
        return user.department_id
    elif attr == 'club_memberships':
        from backend.models.club import Membership
        memberships = Membership.query.filter_by(
            member_id=user.id, status='active'
        ).all()
        return [m.club_id for m in memberships]
    else:
        return getattr(user, attr, None)


def _get_resource_attr(resource, key):
    """Get attribute from resource (dict or model)."""
    if isinstance(resource, dict):
        return resource.get(key)
    return getattr(resource, key, None)
