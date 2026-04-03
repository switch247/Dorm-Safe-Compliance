"""API tests for admin endpoints."""
import pytest


class TestAdminUsers:
    def test_list_users(self, auth_client):
        resp = auth_client.get('/admin/users')
        assert resp.status_code == 200

    def test_create_user_page(self, auth_client):
        resp = auth_client.get('/admin/users/create')
        assert resp.status_code == 200

    def test_standard_user_denied(self, user_auth_client):
        resp = user_auth_client.get('/admin/users')
        assert resp.status_code == 403


class TestAdminRoles:
    def test_list_roles(self, auth_client):
        resp = auth_client.get('/admin/roles')
        assert resp.status_code == 200


class TestPermissionSimulation:
    def test_simulation_page(self, auth_client):
        resp = auth_client.get('/admin/permissions/simulate')
        assert resp.status_code == 200

    def test_standard_user_denied(self, user_auth_client):
        resp = user_auth_client.get('/admin/permissions/simulate')
        assert resp.status_code == 403


class TestAuditLog:
    def test_view_audit_log(self, auth_client):
        resp = auth_client.get('/admin/audit')
        assert resp.status_code == 200
