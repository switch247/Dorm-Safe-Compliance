"""Audit logging service — records all critical actions."""
from backend.extensions import db
from backend.models.system import AuditLog
from backend.logging import get_logger

logger = get_logger('audit')


def log_action(tenant_id, user_id, action, resource_type=None,
               resource_id=None, details=None, ip_address=None):
    """Record an audit log entry."""
    entry = AuditLog(
        tenant_id=tenant_id,
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details,
        ip_address=ip_address,
    )
    db.session.add(entry)
    db.session.flush()
    logger.info(f'[audit][{action}] user={user_id} resource={resource_type}:{resource_id} '
                 f'{details or ""}')
    return entry


def get_audit_log(tenant_id, resource_type=None, resource_id=None,
                  user_id=None, limit=50, offset=0):
    """Query audit log with optional filters."""
    query = AuditLog.query.filter_by(tenant_id=tenant_id, is_deleted=False)

    if resource_type:
        query = query.filter_by(resource_type=resource_type)
    if resource_id:
        query = query.filter_by(resource_id=resource_id)
    if user_id:
        query = query.filter_by(user_id=user_id)

    return query.order_by(AuditLog.created_at.desc()).offset(offset).limit(limit).all()
