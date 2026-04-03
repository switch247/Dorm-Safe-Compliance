"""Tenant isolation middleware — ensures all queries are tenant-scoped."""
from flask import g

from backend.extensions import db
from backend.logging import get_logger

logger = get_logger('tenant')


def tenant_query(model_class):
    """Return a query pre-filtered by the current tenant.

    Usage:
        rooms = tenant_query(Room).filter_by(is_active=True).all()
    """
    tenant_id = g.get('tenant_id')
    if not tenant_id:
        logger.warning(f'[tenant][query] No tenant_id in context for {model_class.__name__}')
        return model_class.query.filter(False)  # Return empty query

    return model_class.query.filter_by(tenant_id=tenant_id, is_deleted=False)


def ensure_tenant_access(resource):
    """Verify that a resource belongs to the current tenant. Returns True/False."""
    tenant_id = g.get('tenant_id')
    if not tenant_id:
        return False
    return getattr(resource, 'tenant_id', None) == tenant_id
