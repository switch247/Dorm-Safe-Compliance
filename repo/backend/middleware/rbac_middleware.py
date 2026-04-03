"""RBAC middleware — permission-checking decorators for routes."""
from functools import wraps
from flask import g

from backend.services.permission_service import check_permission
from backend.utils.htmx import forbidden_response, is_htmx_request
from backend.logging import get_logger

logger = get_logger('rbac')


def requires_permission(codename, resource_loader=None):
    """Decorator: require a specific permission to access a route.

    Args:
        codename: Permission codename (e.g. 'inspection.record.create')
        resource_loader: Optional callable(kwargs) that returns the resource
                         for ABAC evaluation. Receives route kwargs.
    """
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            user = g.get('current_user')
            if not user:
                return forbidden_response('Authentication required.')

            resource = None
            if resource_loader:
                resource = resource_loader(**kwargs)

            result = check_permission(user, codename, resource)

            if not result.allowed:
                logger.info(f'[rbac][denied] user={user.username} '
                             f'permission={codename} reason={result.reason}')
                return forbidden_response(result.reason)

            return f(*args, **kwargs)
        return decorated
    return decorator


def requires_any_permission(*codenames):
    """Decorator: require at least one of the given permissions."""
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            user = g.get('current_user')
            if not user:
                return forbidden_response('Authentication required.')

            for codename in codenames:
                result = check_permission(user, codename)
                if result.allowed:
                    return f(*args, **kwargs)

            logger.info(f'[rbac][denied] user={user.username} '
                         f'none of permissions={codenames}')
            return forbidden_response('Insufficient permissions.')
        return decorated
    return decorator
