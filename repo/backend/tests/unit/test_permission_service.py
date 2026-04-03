"""Unit tests for RBAC + ABAC permission service."""
import pytest
from backend.services.permission_service import check_permission, get_user_permissions


class TestRBACCheck:
    def test_admin_has_all_permissions(self, app, admin_user):
        with app.app_context():
            result = check_permission(admin_user, 'inspection.record.create')
            assert result.allowed is True

    def test_standard_user_limited(self, app, standard_user):
        with app.app_context():
            # Standard user can view but not create
            view_result = check_permission(standard_user, 'inspection.record.view')
            assert view_result.allowed is True

            create_result = check_permission(standard_user, 'admin.users.create')
            assert create_result.allowed is False

    def test_unknown_permission(self, app, admin_user):
        with app.app_context():
            result = check_permission(admin_user, 'nonexistent.permission')
            assert result.allowed is False
            assert 'Unknown' in result.reason

    def test_no_user(self, app):
        with app.app_context():
            result = check_permission(None, 'inspection.record.view')
            assert result.allowed is False

    def test_traces_included(self, app, admin_user):
        with app.app_context():
            result = check_permission(admin_user, 'inspection.record.create')
            assert len(result.traces) > 0


class TestABACCheck:
    def test_abac_with_matching_resource(self, app, admin_user):
        with app.app_context():
            # Admin should pass even with resource check
            resource = {'tenant_id': admin_user.tenant_id}
            result = check_permission(admin_user, 'inspection.record.create', resource)
            assert result.allowed is True


class TestGetUserPermissions:
    def test_admin_permissions(self, app, admin_user):
        with app.app_context():
            perms = get_user_permissions(admin_user)
            assert 'inspection.record.create' in perms
            assert 'admin.users.view' in perms
            assert len(perms) > 10

    def test_standard_user_permissions(self, app, standard_user):
        with app.app_context():
            perms = get_user_permissions(standard_user)
            assert 'inspection.record.view' in perms
            assert 'admin.users.create' not in perms

    def test_no_user(self, app):
        with app.app_context():
            perms = get_user_permissions(None)
            assert len(perms) == 0
