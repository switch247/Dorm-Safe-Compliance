"""API tests for RBAC enforcement across routes."""
import pytest


class TestRBACEnforcement:
    def test_admin_can_access_admin_routes(self, auth_client):
        resp = auth_client.get('/admin/users')
        assert resp.status_code == 200

    def test_standard_user_cannot_access_admin(self, user_auth_client):
        resp = user_auth_client.get('/admin/users')
        assert resp.status_code == 403

    def test_standard_user_can_view_inspections(self, user_auth_client):
        resp = user_auth_client.get('/inspections/records')
        assert resp.status_code == 200

    def test_unauthenticated_gets_redirected(self, client):
        resp = client.get('/admin/users')
        assert resp.status_code in (302, 403)

    def test_htmx_forbidden_returns_fragment(self, user_auth_client):
        resp = user_auth_client.get('/admin/users',
                                     headers={'HX-Request': 'true'})
        assert resp.status_code == 403
        assert b'Access Denied' in resp.data or b'permission' in resp.data.lower()


class TestTenantIsolation:
    def test_query_scoped_to_tenant(self, app, auth_client, admin_user):
        """Verify that queries are automatically scoped to the user's tenant."""
        from backend.middleware.tenant_middleware import tenant_query
        from backend.models.location import Building
        from flask import g

        with app.test_request_context():
            g.tenant_id = admin_user.tenant_id
            buildings = tenant_query(Building).all()
            for building in buildings:
                assert building.tenant_id == admin_user.tenant_id

    def test_empty_tenant_returns_empty(self, app):
        """If no tenant_id in context, return empty query."""
        from backend.middleware.tenant_middleware import tenant_query
        from backend.models.location import Building
        from flask import g

        with app.test_request_context():
            g.tenant_id = None
            buildings = tenant_query(Building).all()
            assert len(buildings) == 0
